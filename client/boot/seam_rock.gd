class_name SeamRock
extends Node3D
## A seam of ore in a rock face: broken stone with metal in it that glows as it heats. -Z points out of
## the rock. Shows `SeamState` of tl-core; it decides nothing.

const SPENT := Color(0.45, 0.42, 0.4)
const DUST := Color(0.5, 0.45, 0.4)
const SIZE := Vector3(0.75, 0.6, 0.24)
## Word of a seam comes five times a second, so work on it is taken to go on this long after the last, seconds.
const STILL := 0.45
## Between two puffs of drill dust. Ships and crates want theirs from the same few.
const PUFF_MS := 600

var state := {"heat": 0.0, "tested": null, "drilled": 0.0, "ready": false, "gone": false}
var _stone := VfxKit.material("seam_rock", {"ore": preload("res://assets/places/tex/ore_a.jpg"), "ore_n": preload("res://assets/places/tex/ore_n.jpg"),
	"ore_r": preload("res://assets/places/tex/ore_r.jpg"), "noise": VfxKit.noise2()})
var _lump: MeshInstance3D
var _glow: OmniLight3D
var _sparks: Node3D
var _warming := 0.0
var _next_puff := 0


static func create(number: int) -> SeamRock:
	var it := SeamRock.new()
	it._build(number)
	return it


## What the glow of hot rock looks like, from dull red to pale yellow.
static func heat_colour(heat: float) -> Color:
	return Color(0.8, 0.09, 0.02).lerp(Color(1.0, 0.62, 0.2), clampf((heat - 0.2) / 0.7, 0.0, 1.0))


func show_state(to: Dictionary) -> void:
	if is_inside_tree():
		_show_work(to)
	state = to
	var heat: float = state["heat"]
	var gone: bool = state["gone"]
	# Worked out: only a dark hollow is left where the lump was.
	_lump.scale = Vector3(1.0, 1.0, 0.25) if gone else Vector3.ONE
	var glow := smoothstep(0.1, 1.0, heat)
	_stone.set_shader_parameter("tint", SPENT if gone else Color.WHITE)
	_stone.set_shader_parameter("spent", gone)
	_stone.set_shader_parameter("glow", heat_colour(heat))
	_stone.set_shader_parameter("heat", heat)
	_glow.visible = glow > 0.02
	_glow.light_color = heat_colour(heat)
	_glow.light_energy = glow


## Sparks where the cutter burns, dust from the drill, and a cloud of it when the rock gives way.
func _show_work(to: Dictionary) -> void:
	var up := global_basis.y.normalized()
	var face := to_global(Vector3(0, 0, -SIZE.z))
	var bursts := VfxRoot.current.bursts if VfxRoot.current else null
	var dust := VfxRoot.current.ground_colour() if VfxRoot.current else DUST
	if to["gone"] and not state["gone"]:
		_warming = 0.0
		if bursts:
			bursts.dust(face, up, 1.6, 1.0, dust)
	elif to["drilled"] > state["drilled"] and bursts and Time.get_ticks_msec() > _next_puff:
		_next_puff = Time.get_ticks_msec() + PUFF_MS
		bursts.dust(face, up, 0.9, 1.0, dust)
	elif to["heat"] > state["heat"]:
		_warming = STILL
		if _sparks == null:
			_sparks = PlaceVfx.welding_sparks()
			_sparks.position.z = -SIZE.z
			_sparks.rotation.y = PI # they fly out of the rock
			add_child(_sparks)
		if VfxRoot.current:
			PlaceVfx.set_quality(_sparks, VfxRoot.current.quality)
		_light(true)
	set_process(_sparks != null)


func _process(delta: float) -> void:
	_warming -= delta
	if _sparks == null or _warming > 0.0:
		return
	_light(false)
	if _warming < -1.0: # the last of them have gone out
		_sparks.queue_free()
		_sparks = null
		set_process(false)


func _light(on: bool) -> void:
	PlaceVfx.run(_sparks, on)
	for part: Node3D in _sparks.get_children().slice(1): # the arc and its bright tip
		part.visible = on


func _build(number: int) -> void:
	_lump = MeshInstance3D.new()
	_lump.mesh = _lump_mesh(number)
	_lump.material_override = _stone
	add_child(_lump)
	_glow = OmniLight3D.new()
	_glow.position.z = -0.6
	_glow.omni_range = 4.0
	add_child(_glow)
	show_state(state)


## A big stone in the middle and smaller ones round it, all half in the wall.
static func _lump_mesh(number: int) -> ArrayMesh:
	var rng := RandomNumberGenerator.new()
	rng.seed = number
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	_broken(st, rng, Vector3.ZERO, SIZE * Vector3(1.0, 1.15, 1.4))
	var turn := rng.randf_range(0.0, TAU)
	for i in 10:
		var a := turn + (i + rng.randf_range(-0.25, 0.25)) * TAU / 10
		var big := rng.randf_range(0.22, 0.44)
		_broken(st, rng, Vector3(cos(a) * SIZE.x, sin(a) * SIZE.y, 0) * rng.randf_range(0.5, 0.8), Vector3(big * 1.25, big, big * 0.8))
	return st.commit()


## A stone with flat broken faces: a box with its corners and sides struck off.
static func _broken(st: SurfaceTool, rng: RandomNumberGenerator, at: Vector3, size: Vector3) -> void:
	var cuts: Array[Plane] = []
	for way: Vector3 in [Vector3.RIGHT, Vector3.LEFT, Vector3.UP, Vector3.DOWN, Vector3.FORWARD, Vector3.BACK]:
		cuts.append(Plane(way, rng.randf_range(0.8, 1.0)))
	for i in 16:
		cuts.append(Plane(Vector3(rng.randfn(), rng.randfn(), rng.randfn()).normalized(), rng.randf_range(0.55, 0.85)))
	for c in cuts:
		var side := c.normal.cross(Vector3.UP if absf(c.normal.y) < 0.9 else Vector3.RIGHT).normalized() * 3.0
		var up := c.normal.cross(side)
		var face := PackedVector3Array([side + up, up - side, -side - up, side - up])
		for i in 4:
			face[i] += c.normal * c.d
		for other in cuts:
			if other != c and face.size() > 2:
				face = Geometry3D.clip_polygon(face, other)
		for i in range(1, face.size() - 1):
			for p: Vector3 in [face[0], face[i + 1], face[i]]:
				# Worn edges catch the light a little.
				st.set_normal(((c.normal + p * 0.3) / size).normalized())
				st.add_vertex(at + p * size)
