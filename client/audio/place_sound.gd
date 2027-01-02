class_name PlaceSound
extends SoundPart
## What a place sounds like where the player stands: background, room air, machines, tram.
## Also knows how much of a sound gets from one room to another. The spots are in PlaceSpots.

const LOOK := 0.2  ## Seconds between two looks round.
const SILENT := -60.0
const WALL := -17.0
const DOORWAY := -5.0  ## The same wall with its door open.
const HULL := -18.0  ## Heard inside a shut ship.
const NEAR := 28.0  ## How close a spot must be to be awake, unless it says otherwise.
const ARM := 1.6  ## A worker this near to their place at the bench is at work.
const CROWD := "bed/vantry_street"  ## Mostly voices. Set down where the people are.
const CROWD_NEAR := 25.0
const ORU := 2
const LOW := 3000.0  ## Metres up at which Oru's wind is no longer that of its ground.

var place: Place  ## The place the player is in, or whose ship they are in. Null in the open.
var room := {}  ## Its room, from PlaceSpots.
var open_ship := true  ## False aboard a ship with every outer door shut.
var sky := 0.0  ## Air density outside.
var _left := 0.0
var _bed := ""
var _spots: Array[PlacedSound] = []
var _specs: Array[Dictionary] = []  # of each of _spots
var _shows: Array[Dictionary] = []  # {spec, vfx, sound}: vfx is null until first needed
var _quality := -1
var _crowd: LoopLayer
var _crowd_level := 0.0


func forget() -> void:
	_leave()
	_bed = ""
	_left = 0.0


func hear(dt: float, me: Dictionary) -> void:
	if director.stage == null or not me.has("id"):
		return
	_left -= dt
	if _left <= 0.0:
		_left = LOOK
		_look_round(me)
	if _crowd:
		_crowd.to(_crowd_level, dt)
	for s in _shows:
		if s.vfx and s.sound:
			var t: float = s.sound.at_second()
			PlaceVfx.run(s.vfx, t >= s.spec.show.x and t < s.spec.show.y)


## What walls, hulls and vacuum take from a sound at a drawn point, dB. SILENT or less is nothing at all.
## `door` is the place's door the sound itself comes from: both its sides hear it.
func loss_to(at: Vector3, door := "") -> float:
	var there := _find(at)
	var where: Place = there.get("place")
	var other: Dictionary = there.get("room", {})
	if room.get("hall", false) or other.get("hall", false):
		if where != place:
			return SILENT * 2.0
	elif sky <= AudioMix.NO_AIR:
		return SILENT * 2.0
	var db := 0.0
	if director.aboard >= 0:
		db = DOORWAY if open_ship else HULL
	if is_same(room, other):
		return db
	for side: Array in [[place, room], [where, other]]:
		var between: String = side[1].get("door", "")
		if side[1].get("walls", false) and (door == "" or between != door):
			db += DOORWAY if between != "" and side[0].point_open(between) > 0.1 else WALL
	return db


## Drops the sounds and effects of the place.
func _leave() -> void:
	for s in _spots:
		if is_instance_valid(s):
			s.queue_free()
	for s in _shows:
		if s.vfx and is_instance_valid(s.vfx):
			s.vfx.queue_free()
	if _crowd and is_instance_valid(_crowd.player):
		_crowd.player.queue_free()
	_spots.clear()
	_specs.clear()
	_shows.clear()
	_crowd = null
	_crowd_level = 0.0
	place = null
	room = {}


func _look_round(me: Dictionary) -> void:
	var aboard := director.aboard
	var body: Transform3D = director._game.call("transform_of", aboard if aboard >= 0 else me["id"])
	var ear := body.origin if aboard >= 0 else body * Vector3(0, 1.5, 0)
	var world: Variant = director.get_parent().get("world")
	var around: Dictionary = world.surroundings if world is World else {}
	sky = float(around.get("air_density", me.get("air_density", 0.0)))
	open_ship = aboard < 0 or _ship_open(aboard)
	var found := _find(ear, true)
	if found.get("place") != place:
		_leave()
		place = found.get("place")
		if place:
			_fit()
	room = found.get("room", {})
	director.room_air = aboard < 0 and not room.is_empty() and (room.get("hall", false) or room.get("walls", false))
	var bed: String = room.get("bed", "")
	if bed == "" and int(around.get("planet", -1)) == ORU and float(around.get("altitude", INF)) < LOW:
		bed = "oru_wind"
	if not open_ship:
		bed = ""
	if bed != _bed:
		_bed = bed
		director.set_place(bed)
	if place:
		_wake_near(ear)
		_gather(ear)


func _ship_open(ship: int) -> bool:
	var model: ShipModel = director.stage.ships.get(ship)
	return model != null and model.data.doors.any(func(d: Dictionary) -> bool: return "outside" in d.joins and model.door_open(d.group) > 0.1)


## {place, room} round a drawn point, or {}. With `stay`, the room you are in reaches a little further, so that
## standing in a doorway does not switch back and forth. Places stand in one another at Vantry, whose canyon
## holds its hall and its pits, so of those that have the point the smallest room counts.
func _find(at: Vector3, stay := false) -> Dictionary:
	var best := {}
	for p: Place in director.stage.places.values():
		if p.slowly and not p.data.has("name"):
			continue # an outpost still on its way from the disk has no rooms or machines yet
		var here := p.to_local(at)
		for r: Dictionary in PlaceSpots.rooms(p):
			var box: AABB = r.box
			if stay and p == place and is_same(r, room):
				box = box.grow(0.3 if r.get("hall", false) else clampf(box.get_shortest_axis_size() * 0.12, 0.4, 4.0))
			if box.has_point(here):
				if best.is_empty() or r.box.get_volume() < best.room.box.get_volume():
					best = {"place": p, "room": r}
				break # the first of a place
	return best


func _fit() -> void:
	for spec: Dictionary in PlaceSpots.spots(place):
		var parent: Node3D = place
		var at: Vector3 = spec.get("at", Vector3.ZERO)
		if spec.has("node"):
			parent = place.get_node_or_null(NodePath(spec.node))
			if parent == null:
				continue
			at = (parent as MeshInstance3D).get_aabb().get_center()
		var s: PlacedSound = null
		if spec.has("sound") and SoundBank.shared().has(spec.sound):
			s = PlacedSound.new()
			s.sound = spec.sound
			s.extra_db = spec.get("db", 0.0)
			s.only_moving = spec.get("moving", false)
			s.shortest_wait = spec.get("wait", Vector2.ZERO).x
			s.longest_wait = spec.get("wait", Vector2.ZERO).y
			s.position = at
			parent.add_child(s)
			s.wake(false)
			_spots.append(s)
			_specs.append(spec)
		if spec.has("vfx"):
			_shows.append({"spec": spec, "vfx": null, "sound": s})


func _wake_near(ear: Vector3) -> void:
	for i in _spots.size():
		var s := _spots[i]
		var spec := _specs[i]
		var near: bool = s.global_position.distance_to(ear) < spec.get("near", NEAR)
		if near and spec.has("worker"):
			near = _at_work(spec.worker)
		if near and spec.has("on"):
			near = place.point_open(spec.on) > 0.5
		if near:
			s.loss = loss_to(s.global_position) if open_ship else SILENT * 2.0
		s.wake(near)
	var root := VfxRoot.current
	if root == null:
		return
	for s in _shows:
		var from: Vector3 = place.to_global(s.spec.at)
		var near: bool = from.distance_to(ear) < s.spec.get("near", 60.0)
		if near and s.vfx == null:
			s.vfx = _show(s.spec)
			PlaceVfx.set_quality(s.vfx, root.quality)
		if s.vfx:
			s.vfx.visible = near
	if root.quality != _quality:
		_quality = root.quality
		for s in _shows:
			if s.vfx:
				PlaceVfx.set_quality(s.vfx, _quality)


func _show(spec: Dictionary) -> Node3D:
	var v: Node3D
	match spec.vfx:
		"steam":
			v = PlaceVfx.steam_vent()
			v.scale = Vector3.ONE * 0.6
		"street_dust":
			v = PlaceVfx.street_dust(spec.size)
	v.position = spec.at
	place.add_child(v)
	if spec.has("show"):
		PlaceVfx.run(v, false)
	return v


func _at_work(where: Vector3) -> bool:
	return place.residents != null and place.residents._who.any(func(w: Dictionary) -> bool:
		return w.has("pose") and w.pose.vel == Vector3.ZERO and w.pose.at.distance_to(where) < ARM)


## The voices sit in the middle of whoever is near, and are as strong as they are many. Two people are no crowd.
func _gather(ear: Vector3) -> void:
	var count := 0
	var mid := Vector3.ZERO
	if room.get("crowd", false) and place.residents:
		var here := place.to_local(ear)
		for w: Dictionary in place.residents._who:
			if w.has("pose") and w.pose.at.distance_to(here) < CROWD_NEAR:
				count += 1
				mid += w.pose.at
	_crowd_level = 0.0
	if count < 3 or not open_ship:
		return
	mid = mid / count + Vector3.UP * 1.6
	if _crowd == null:
		_crowd = LoopLayer.new(place, CROWD, true, 2.0, 2.0)
		_crowd.player.unit_size = 5.0
		_crowd.player.position = mid
	_crowd.player.position = _crowd.player.position.lerp(mid, 0.2)
	_crowd_level = minf((count - 2) / 10.0, 0.7) * db_to_linear(DOORWAY if director.aboard >= 0 else 0.0)
