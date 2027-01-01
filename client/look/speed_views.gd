class_name SpeedViews
extends Node3D
## The fixed views that the budget check counts (look/lab/view_costs.gd) and that F5 times on a player's computer
## (SpeedTest). On foot, somebody walks up and down beside the camera, as the player's own body does: lamps draw their
## shadows again whenever anybody moves near them, so a view with nobody in it looks far cheaper than play is. Changing one makes old numbers hard to compare, so add a view instead.

const HANGAR_AT := Vector3(0, 60, -63)
const BODIES := ["body_m", "body_f", "body_m2", "body_f2"]
const VIEWS := {
	# The whole of Corrin Ring, with the Tern parked in the first hangar, as a player starts.
	"hangar": {"set": "ring", "cam": Vector3(-20.4, 1.9, 27.3), "to": Vector3(1.5, 5.6, -6.0), "fov": 72.0},
	"hangar_wall": {"set": "ring", "cam": Vector3(12.0, 1.62, 29.6), "to": Vector3(10.2, 0.95, 31.6), "fov": 75.0},
	# The arrivals hall on the wheel, in the hall's own metres: with the 20 nearest of its own people, and with 80 players besides.
	"hall": {"set": "ring", "in": "hall", "cam": Vector3(-1.0, 5.75, 39.0), "to": Vector3(0.5, 2.4, -10.0), "fov": 72.0},
	"hall_full": {"set": "ring", "in": "hall", "cam": Vector3(-1.0, 5.75, 39.0), "to": Vector3(0.5, 2.4, -10.0), "fov": 72.0, "people": 80},
	"cockpit": {"set": "ring", "seat": "pilot"},
	"hold": {"set": "ring", "room": "hold"},
	"galley": {"set": "ring", "room": "galley"},
	"bunks": {"set": "ring", "room": "bunks"},
	"outside_ring": {"set": "ring", "cam": Vector3(-470.0, 150.0, 313.0), "to": Vector3(0.0, -50.0, 63.0), "fov": 60.0},
	# As many ships and engines as one sky may hold.
	"ships_22": {"set": "ring", "cam": Vector3(-470.0, 150.0, 313.0), "to": Vector3(0.0, -50.0, 63.0), "fov": 60.0, "ships": 21},
	"pad": {"set": "vantry", "cam": Vector3(-24.0, 13.5, -33.0), "to": Vector3(0.0, 1.0, 2.0), "fov": 62.0},
	"street": {"set": "vantry", "cam": Vector3(37.3, 1.95, 0.1), "to": Vector3(60.0, 2.9, 0.0), "fov": 70.0},
	# The same with 30 players walking in it, besides the people who live there.
	"street_full": {"set": "vantry", "cam": Vector3(37.3, 1.95, 0.1), "to": Vector3(60.0, 2.9, 0.0), "fov": 70.0, "people": 30},
	"city": {"set": "vantry", "cam": Vector3(-52.0, 104.0, -350.0), "to": Vector3(-215.0, -8.0, 260.0), "fov": 66.0},
	"cockpit_pad": {"set": "vantry", "seat": "pilot"},
}

var ship: ShipModel
var view: Dictionary = {}
var _set := ""
var _frame := 0
var _beside := Vector3.INF  # where the player's own body would be
var _places: Array[Place] = []
var _extra := Node3D.new()
var _walkers: Array[Node3D] = []
var _crowd := CrowdShadows.new()
var _flames: Array[ShipVfx] = []


## Builds the place that the view called `name` is in, unless it stands already. Takes seconds.
func build(name: String) -> void:
	if VIEWS[name].set == _set:
		return
	_set = VIEWS[name].set
	_places.clear()
	for c in get_children():
		c.free()
	var ring := _set == "ring"
	if ring:
		var all := CorrinRing.new()
		add_child(all)
		all.position = -HANGAR_AT
		_places.append_array(all.find_children("*", "Place", true, false))
	else:
		var p := Place.new()
		p.place = _set
		add_child(p)
		p.show_group("standin_terrain", false)
		_places.append(p)
	ship = _ship(self, Vector3(3, 0, 0) if ring else Vector3.ZERO, 180.0 if ring else 90.0, 1.0, 0.0)


## Puts `cam` in the view. Call `run` every frame from then on.
func show_view(name: String, cam: Camera3D) -> void:
	view = VIEWS[name]
	if is_instance_valid(_extra):
		_extra.free()
	_extra = Node3D.new()
	add_child(_extra)
	_walkers.clear()
	_flames.clear()
	ship.set_aboard(view.has("room") or view.has("seat"))
	if view.has("seat"):
		cam.fov = 85.0
		cam.global_transform = ship.global_transform * ship.data.eye(view.seat)
	elif view.has("room"):
		cam.fov = 85.0
		var r := ship.data.room(view.room)
		var from := Vector3((r.min.x + r.max.x) * 0.5, r.min.y + 1.65, r.max.z - 0.4)
		cam.global_transform = ship.global_transform * Transform3D(Basis(), from).looking_at(Vector3(from.x, r.min.y + 1.2, r.min.z))
	else:
		cam.fov = view.fov
		cam.look_at_from_position(view.cam, view.to)
		if view.has("in"):
			cam.global_transform = _hall().global_transform * cam.global_transform
	for i: int in view.get("ships", 0):
		var away := 45.0 + 18.0 * i
		var side := (float(i * 7 % 21) / 20.0 - 0.5) * 0.9
		var up := (float(i * 5 % 21) / 20.0 - 0.5) * 0.45
		_ship(_extra, cam.global_transform * Vector3(side * away, up * away, -away), 25.0 * i, 0.0, 1.0)
	var indoors: bool = view.has("room") or name.begins_with("hangar")
	_beside = cam.global_transform.origin + cam.global_transform.basis.z * 0.6 - Vector3(0, 1.62, 0) if indoors else Vector3.INF
	for i: int in view.get("people", 0) + int(indoors) if ClassDB.class_exists("PersonRig") else 0:
		var rig: Node3D = ClassDB.instantiate("PersonRig")
		_extra.add_child(rig)
		var body: String = BODIES[i % 4]
		rig.set_look("res://assets/character/%s.glb" % body, "res://assets/character/%s%s.glb" % ["suit_dray_" if i % 3 == 0 else "work_", body], false)
		if view.has("room"):
			rig.light_layer = ShipModel.INSIDE_LAYER  # as the game does, so that they do not wake the lamps outside
		elif indoors:
			rig.light_layer = Place.INDOOR_LAYER
		_walkers.append(rig)


## Moves everything on, as the game would. `seconds` is the world's clock.
func run(seconds: float, dt: float, eye: Vector3) -> void:
	for c in get_children():
		if c is CorrinRing:
			c.look_from(eye)
	for p in _places:
		p.run_to(seconds, eye)
	_walk(seconds)
	for i in _walkers.size():  # in play this takes a few frames
		_crowd.run(_walkers, eye, Quality.level("shadows"))
	_frame += 1
	for i in _flames.size():
		var every := VfxRoot.frames_between(_flames[i].global_position.distance_to(eye))
		if (_frame + i) % every == 0:
			_flames[i].update({"mode": 1, "throttle": 1.0, "air_density": 0.0, "height": 1e6}, dt * every)


func _hall() -> Place:
	return _places.filter(func(p: Place) -> bool: return p.place == "corrin_hall")[0]


func _walk(seconds: float) -> void:
	if view.has("in") and _walkers:
		var hall := _hall()
		for i in _walkers.size():
			var way := 1.0 if i % 2 == 0 else -1.0
			var a := (fposmod(i * 7.3 + way * seconds * 1.4, 84.0) - 42.0) / 224.0
			var at := Vector3((i * 5 % 13 - 6) * 0.75, 224.0 - 224.0 * cos(a), 224.0 * sin(a))
			var stand := hall.global_transform * Transform3D(hall.residents.tilt(at) * Basis(Vector3.UP, 0.0 if way < 0.0 else PI), at)
			_walkers[i].set_motion(stand.origin, stand.basis, stand.basis.z * -1.4, 0, 0.0, 0.0)
		return
	if _beside.is_finite() and _walkers:
		_walkers[0].set_motion(_beside + Vector3(sin(seconds * 2.0) * 0.5, 0, 0), Basis(), Vector3(cos(seconds * 2.0), 0, 0), 0, 0.0, 0.0)
		return
	for i in _walkers.size():
		var way := 1.0 if i % 2 == 0 else -1.0
		var x := 40.0 + fposmod(i * 7.3 + way * seconds * 1.4, 32.0)
		_walkers[i].set_motion(Vector3(x, 0.3, (i % 7 - 3) * 0.7), Basis(Vector3.UP, -way * PI * 0.5), Vector3(way * 1.4, 0, 0), 0, 0.0, 0.0)


## Which body of the world the view is at, and where, for World.set_view.
func where(eye: Vector3) -> Array:
	var at := eye + (HANGAR_AT if _set == "ring" else Vector3.ZERO)
	return [5 if _set == "ring" else 7, at.x, at.y, at.z]


func _ship(under: Node3D, at: Vector3, yaw: float, gear: float, throttle: float) -> ShipModel:
	var s := ShipModel.create("tern")
	under.add_child(s)
	s.rotation_degrees.y = yaw
	s.position = at - Vector3(0, s.data.ground * gear, 0)
	s.set_group("gear", gear)
	s.apply_visible({"throttle": throttle, "lift": 0.0, "skin_temp": 290.0, "gear": gear})
	s.set_lights("nav", true)
	var fx := ShipVfx.new()
	s.add_child(fx)
	fx.setup(s)
	fx.quality = Quality.level("effects")
	if throttle > 0.0:
		_flames.append(fx)
	return s
