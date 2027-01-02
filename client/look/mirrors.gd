class_name Mirrors
extends RefCounted
## Hands out the 64 places Godot has for reflections (ReflectionProbe) in one world. A 65th closes the game: the
## renderer writes past the end of its list. A hidden probe, or one behind you, keeps its place for as long as it exists,
## so walking past enough rooms used to be enough. Every probe goes through `keep`, which a test of client/look checks.
##
## Those nearest the camera have a place and the rest have none: they show and light nothing until they are near. One that
## gets a place again is drawn again, once.

## Fewer than Godot's 64, for a probe a tool or a scene of its own may add.
const MOST := 60
## Seconds between looking who is nearest. New probes get their turn in the next frame.
const EVERY := 0.25
## One that has a place only loses it to one nearer than this share of its distance, or two would swap for ever.
const HOLD := 0.8

static var _all: Dictionary[ReflectionProbe, bool] = {}  # and whether it has a place
static var _next := 0  # msec
static var _running := false


## Call it once for each new probe. It has no place until it is in the tree and among the nearest.
static func keep(p: ReflectionProbe) -> void:
	RenderingServer.instance_set_base(p.get_instance(), RID())
	p.tree_entered.connect(_enter.bind(p))
	p.tree_exiting.connect(_leave.bind(p))
	if p.is_inside_tree():
		_enter(p)
	if not _running:
		_running = true
		(Engine.get_main_loop() as SceneTree).process_frame.connect(_look)


static func _enter(p: ReflectionProbe) -> void:
	_all[p] = false
	_next = 0


static func _leave(p: ReflectionProbe) -> void:
	_give(p, false)
	_all.erase(p)


## How many have a place, in all worlds.
static func placed() -> int:
	return _all.values().count(true)


static func has_place(p: ReflectionProbe) -> bool:
	return _all.get(p, false)


static func _look() -> void:
	if Time.get_ticks_msec() < _next:
		return
	_next = Time.get_ticks_msec() + int(EVERY * 1000.0)
	var worlds: Dictionary[World3D, Array] = {}
	for p in _all:
		worlds.get_or_add(p.get_world_3d(), []).append(p)
	for w in worlds:
		share(worlds[w])


## Gives the places of one world to the nearest of its probes. Those hidden come last.
static func share(probes: Array) -> void:
	var near := probes
	if probes.size() > MOST:
		var camera := (probes[0] as ReflectionProbe).get_viewport().get_camera_3d()
		var eye := camera.global_position if camera else Vector3.ZERO
		var order := []
		for p: ReflectionProbe in probes:
			var far := _distance(p, eye) * (HOLD if _all[p] else 1.0)
			order.append([not p.is_visible_in_tree(), far, not _all[p], order.size()])
		order.sort()
		near = order.slice(0, MOST).map(func(o: Array) -> ReflectionProbe: return probes[o[3]])
		for o: Array in order.slice(MOST):  # first, so that there is never one too many
			_give(probes[o[3]], false)
	for p: ReflectionProbe in near:
		_give(p, true)


## From the eye to the box the probe lights, 0 inside it.
static func _distance(p: ReflectionProbe, eye: Vector3) -> float:
	var at := p.global_transform.affine_inverse() * eye
	return at.distance_to(at.clamp(p.size * -0.5, p.size * 0.5))


static func _give(p: ReflectionProbe, place: bool) -> void:
	if _all.get(p, place) != place:
		_all[p] = place
		RenderingServer.instance_set_base(p.get_instance(), p.get_base() if place else RID())
