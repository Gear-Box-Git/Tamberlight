class_name CombatScars
extends Node3D
## The damage on one ship's outside: scorch marks where shots got through, glowing while they are
## fresh. Lives on the ship's model. The marks come from the server, so everybody sees the same ones.

## Seconds a new mark glows.
const COOLS := 7.0
const REACH := 260.0
## Everything but the rooms of the ship we are in: marks go deep enough to come through her ceilings.
const OUTSIDE := VfxKit.SOLID & ~ShipModel.INSIDE_LAYER
## The marks fade out between here and REACH + a third, so a far fight costs nothing.

static var _burnt: ImageTexture
static var _ember: ImageTexture
static var _metal: ImageTexture
static var _metal_orm: ImageTexture

## Each is {"decal", "at", "size", "hot"}.
var marks: Array[Dictionary] = []
## Where armour plates are gone, each by its place.
var bare: Dictionary[Vector3, Decal] = {}


## `look` is what the game says in a "Look" event. `quiet` for damage that was there before we came.
func show_look(look: Dictionary, quiet: bool) -> void:
	var gone: Array = look.get("bare", []).map(func(b: Dictionary) -> Vector3: return b["at"])
	for at: Vector3 in bare.keys():
		if not at in gone: # a dock has put a new one on
			bare[at].queue_free()
			bare.erase(at)
	for b: Dictionary in look.get("bare", []):
		if not bare.has(b["at"]):
			bare[b["at"]] = _bare(b)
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
	if not Soften.on(): # softened, _process brings the glow up
		for o in marks:
			o["decal"].emission_energy = 6.0 * o["hot"]


func _process(dt: float) -> void:
	for m in marks:
		if m["hot"] > 0.0:
			m["hot"] = maxf(m["hot"] - dt / COOLS, 0.0)
			var lit: float = 6.0 * m["hot"] * m["hot"]
			m["decal"].emission_energy = move_toward(m["decal"].emission_energy, lit * Soften.DIM, dt * 6.0) if Soften.on() else lit


## A cold mark, for anything else that is burnt. The caller gives it a size and a place: it looks along its own -y.
static func soot() -> Decal:
	if _burnt == null:
		_paint()
	var d := Decal.new()
	d.cull_mask = VfxKit.SOLID
	d.texture_albedo = _burnt
	d.normal_fade = 0.35
	d.upper_fade = 0.05
	d.lower_fade = 0.05
	d.distance_fade_enabled = true
	return d


## The soot round an old hole in a wreck's side. It faces away from the line down the middle of the ship.
static func burn(at: Vector3, size: float) -> Decal:
	if _burnt == null:
		_paint()
	var d := Decal.new()
	d.cull_mask = VfxKit.SOLID
	d.texture_albedo = _burnt
	d.size = Vector3(size, size, size)
	d.normal_fade = 0.1
	var out := Vector3(at.x, at.y, 0.0).normalized() if Vector2(at.x, at.y).length() > 0.3 else Vector3(0, 0, signf(at.z))
	var side := out.cross(Vector3.BACK if absf(out.z) < 0.9 else Vector3.UP).normalized().rotated(out, at.x * 3.1 + at.z * 1.7)
	d.transform = Transform3D(Basis(side, out, side.cross(out)), at)
	d.distance_fade_enabled = true
	d.distance_fade_begin = REACH
	d.distance_fade_length = REACH / 3.0
	return d


func _decal(m: Dictionary) -> Decal:
	if _burnt == null:
		_paint()
	var d := Decal.new()
	d.cull_mask = OUTSIDE
	d.texture_albedo = _burnt
	d.texture_emission = _ember
	d.emission_energy = 0.0 # until it is hot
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


## The ribs and primer under a plate that is gone.
func _bare(b: Dictionary) -> Decal:
	if _metal == null:
		_paint_metal()
	var d := Decal.new()
	d.cull_mask = OUTSIDE
	d.texture_albedo = _metal
	d.texture_orm = _metal_orm
	d.size = Vector3(b["wide"], b["deep"] + 0.6, b["long"])
	d.normal_fade = 0.3
	d.upper_fade = 0.02
	d.lower_fade = 0.02
	d.sorting_offset = -1.0 # scorch marks lie on top
	d.distance_fade_enabled = true
	d.distance_fade_begin = REACH * 2.0
	d.distance_fade_length = REACH
	var out: Vector3 = b["out"]
	# Along the ship, or across her at the ends.
	var along := Vector3.BACK if absf(out.z) < 0.5 else Vector3.RIGHT
	d.transform = Transform3D(Basis(out.cross(along), out, along), b["at"] - out * b["deep"] * 0.5)
	add_child(d)
	return d


## Once: primer with ribs and rows of bolt holes, and a torn, bright edge.
static func _paint_metal() -> void:
	const N := 256
	var noise := FastNoiseLite.new()
	noise.seed = 11
	noise.frequency = 0.03
	noise.fractal_octaves = 4
	var look := Image.create(N, N, false, Image.FORMAT_RGBA8)
	var orm := Image.create(N, N, false, Image.FORMAT_RGBA8)
	for y in N:
		for x in N:
			var p := Vector2(x + 0.5, y + 0.5) / N * 2.0 - Vector2.ONE
			var rough := noise.get_noise_2d(x, y)
			# Armour comes off in tiles, so the outline goes round whole ones, with a few left at the rim.
			var inside := 1.0
			for side: Vector2i in [Vector2i.ZERO, Vector2i.LEFT, Vector2i.RIGHT, Vector2i.UP, Vector2i.DOWN]:
				var grid := Vector2((p.x + 1.0) * 2.5, (p.y + 1.0) * 3.5)
				var cell := Vector2i(floori(grid.x), floori(grid.y)) + side
				if not _tile_gone(cell):
					var in_cell := grid - Vector2(cell - side)
					var gap := [0.0, in_cell.x / 2.5, (1.0 - in_cell.x) / 2.5, in_cell.y / 3.5, (1.0 - in_cell.y) / 3.5]
					inside = minf(inside, gap[[Vector2i.ZERO, Vector2i.LEFT, Vector2i.RIGHT, Vector2i.UP, Vector2i.DOWN].find(side)])
			inside += minf(noise.get_noise_2d(x * 6.0, y * 6.0), 0.0) * 0.03
			var a := smoothstep(0.0, 0.012, inside)
			var edge := smoothstep(0.045, 0.02, inside)
			var rib := 1.0 if fposmod(p.y * 3.0 + 0.5, 1.0) < 0.14 or fposmod(p.x * 2.0 + 0.5, 1.0) < 0.1 else 0.0
			var bolt := Vector2(fposmod(p.x * 14.0, 1.0) - 0.5, fposmod(p.y * 3.0 + 0.5, 1.0) - 0.22)
			var hole := 1.0 if Vector2(bolt.x / 14.0, bolt.y / 3.0).length() < 0.012 else 0.0
			var worn := clampf(0.5 + rough * 1.6, 0.0, 1.0)
			var c := Color(0.24, 0.27, 0.19).lerp(Color(0.36, 0.35, 0.32), worn) # primer, rubbed to metal
			c = c.lerp(Color(0.5, 0.49, 0.45), rib * 0.8)
			c = c.lerp(Color(0.02, 0.02, 0.02), hole)
			c = c.lerp(Color(0.62, 0.6, 0.56), edge)
			c.a = a
			look.set_pixel(x, y, c)
			var metal := maxf(edge, maxf(rib * 0.8, worn * 0.7))
			orm.set_pixel(x, y, Color(1.0 - hole * 0.7, 0.62 - 0.25 * metal, metal, a))
	look.generate_mipmaps()
	orm.generate_mipmaps()
	_metal = ImageTexture.create_from_image(look)
	_metal_orm = ImageTexture.create_from_image(orm)


## Whether the tile at a place in the five by seven grid of a plate came off.
static func _tile_gone(c: Vector2i) -> bool:
	if c.x < 0 or c.y < 0 or c.x > 4 or c.y > 6:
		return false
	return not c in [Vector2i(0, 0), Vector2i(1, 0), Vector2i(4, 0), Vector2i(4, 1), Vector2i(0, 4), Vector2i(0, 6), Vector2i(3, 6), Vector2i(4, 6)]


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
