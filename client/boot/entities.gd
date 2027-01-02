extends Node3D
## Gives everything the server tells us about a body on screen.
## Grey boxes stand in for ships that have no model yet.

## The server repeats which doors are open just after a place appears. Those must not swing.
const SETTLE_SECONDS := 1.0

## Where a carried crate is, from its carrier's feet. The same as IN_HANDS in tl-client.
const IN_HANDS := Vector3(0, 0.9, -0.55)
const BODIES := ["body_m", "body_f", "body_m2", "body_f2"]

## Someone's body is about to be swapped for another. Whatever hangs on its bones has to come off first.
signal changing(id: int)

@export var scenery: Scenery

var nodes: Dictionary[int, Node3D] = {}
var ships: Dictionary[int, ShipModel] = {}
var people: Dictionary[int, PersonRig] = {}
var rovers: Dictionary[int, RoverModel] = {}
var loads := {} ## the rover that each crate on one is on
## Who sits in which rover, and the seat.
var riders: Dictionary[int, Array] = {}
## What players have made of themselves in the character creator: `Look` of tl-core.
var looks: Dictionary[int, Dictionary] = {}
var scars: Dictionary[int, Array] = {} ## what injuries left on each face, beside the scars in its look
## The everyday clothes players chose, as `Outfit` of tl-core. Seen only without helmet and heavier armour: see `in_clothes`.
var outfits: Dictionary[int, Dictionary] = {}
var _armoured: Dictionary[int, bool] = {}
var _clothed: Dictionary[int, bool] = {} ## as their rig is now
var players: Dictionary[int, bool] = {} # those of them who are not townspeople or guards
## Makes the slate that the player themselves wears, with working screens. Others wear one that only glows.
var own_slate := Callable()
var me := -1
var crates: Dictionary[int, CargoCrate] = {}
## Units out of a ship's bays, by the id that `carrying` has while somebody holds them: a node under their rig. EngineeringRoot keeps them.
var units: Dictionary[int, Node3D] = {}
## Whose gear each pack on the ground is, by name.
var packs: Dictionary[int, String] = {}
## What is in each crate, by the good's key.
var goods: Dictionary[int, String] = {}
## Crates on the ground that went out of sight, behind a wall as often as not: what is in each, the place it
## lies at and where there. The guide leads back to them.
var unseen: Dictionary[int, Array] = {}
## Which seat each person is in, by the seat's name in the ship model.
var seats: Dictionary[int, String] = {}
## Places the server has named, so that its messages about doors find them.
var places: Dictionary[int, Place] = {}
## Bases that players have built.
var bases: Dictionary[int, BaseSite] = {}
## Seams of ore, by "place/point". The state is `SeamState` of tl-core.
var seams: Dictionary[String, SeamRock] = {}
## The air in ships' rooms and what their doors wait for, by "ship/point": the value and when it came.
var locks: Dictionary[String, Array] = {}
## Raiders that players have clamped on to, by id, as `Game.combat` last told of each.
var prizes: Dictionary[int, Dictionary] = {}
## Ships whose models are still loading, by id: what the server has said about each since, to be told again.
var _coming: Dictionary[int, Array] = {}
var _appeared: Dictionary[int, float] = {}
var _tools: Dictionary[int, PersonHands] = {}
var _lit: Dictionary[int, bool] = {}
var _helmets: Dictionary[int, bool] = {}
## How dark each ship was when last heard of.
var _dimmed: Dictionary[int, float] = {}
## Which ships have been given their outside lights, and whether those for landing are on.
var _landing: Dictionary[int, bool] = {}


func _ready() -> void:
	Game.connected.connect(func(you: int) -> void: me = you)
	Game.spawned.connect(_on_spawned)
	Game.despawned.connect(_remove)
	Game.state_changed.connect(_on_state)
	Game.event.connect(_on_event)


func _on_spawned(id: int, info: Dictionary) -> void:
	_remove(id)
	var kind: Dictionary = info["kind"]
	if _has_model(kind.get("model", "")) and not ShipFiles.is_loaded(kind["model"]) and _is_far(id):
		_bring(id, info)
		return
	if kind["type"] == "Place":
		var at := Game.transform_of(id).origin
		var place: Place
		if Game.is_outpost(info.get("body", -1)):  # asked first: its hangars share their files with Corrin's
			place = scenery.open(kind["name"], info["body"], Game.is_on_ground(info["body"]), at)
		else:
			place = scenery.find(kind["name"], at)
		if place == null:
			push_error("The server named a place that is not built here: " + kind["name"])
			return
		places[id] = place
		if place in scenery.rare.values():
			Game.follow(id, place)
		_appeared[id] = _now()
		for point: Dictionary in place.points():
			place.set_point(point["name"], 0.0, 0.0)
		return
	if kind["type"] == "Missile":
		return # drawn by CombatRoot
	if kind["type"] == "Animal":
		return # drawn by AnimalsRoot
	if kind["type"] == "Person":
		if kind["player"]:
			players[id] = true
		if kind.get("look") is Dictionary:
			looks[id] = kind["look"]
		if kind.get("outfit") is Dictionary:
			outfits[id] = kind["outfit"]
		_person(id)
		return
	if kind["type"] == "Ember":
		nodes[id] = Ember.create(kind["left"])
		add_child(nodes[id])
		Game.follow(id, nodes[id])
		return
	if kind["type"] == "Base":
		_base(id, kind)
		return
	if kind["type"] == "Rover":
		rovers[id] = RoverModel.create(kind["model"], id)
		nodes[id] = rovers[id]
		add_child(rovers[id])
		Game.follow(id, rovers[id])
		_seat_riders()
		return
	if kind["type"] == "Crate":
		crates[id] = CargoCrate.create(kind["good"])
		unseen.erase(id)
		goods[id] = kind["good"]
	if kind["type"] == "Pack":
		packs[id] = kind["name"]
	var node: Node3D
	if kind["type"] == "Stuck":
		node = StuckThing.create(kind["kind"], kind["size"])
	else:
		node = crates[id] if crates.has(id) else (FightPeople.pack() if packs.has(id) else _ship(id, kind["model"]))
	nodes[id] = node
	add_child(node)
	_appeared[id] = _now()
	Game.follow(id, node)
	if ships.has(id):
		VfxRoot.current.fit(id, node)


static func _has_model(ship: String) -> bool:
	return ResourceLoader.exists("res://assets/ships/%s/%s_in.glb" % [ship, ship])


## Nobody notices a ship that far off a second late, but a game that stops for half a second is felt at once.
func _is_far(id: int) -> bool:
	var cam := get_viewport().get_camera_3d()
	return cam != null and nodes.has(me) and Game.transform_of(id).origin.distance_to(cam.global_position) > 150.0


func _bring(id: int, info: Dictionary) -> void:
	var said := []
	_coming[id] = said
	await ShipFiles.load_quietly(info["kind"]["model"], get_tree())
	if not is_inside_tree() or not _coming.has(id) or not is_same(_coming[id], said):
		return  # it went, or came anew, meanwhile
	_coming.erase(id)
	# Whether she is a prize was told when she was first seen, and is not told again.
	var prize: Dictionary = prizes.get(id, {})
	_on_spawned(id, info)
	if not prize.is_empty():
		prizes[id] = prize
	for again: Callable in said:
		again.call()


func _ship(id: int, model: String) -> Node3D:
	if not _has_model(model):
		return _grey_ship()
	var ship := ShipModel.create(model)
	if ship == null:
		return _grey_ship()
	ships[id] = ship
	return ship


func body_of(id: int) -> String:
	return looks[id]["body"] if looks.has(id) else BODIES[id % BODIES.size()]


## The look its player chose, with the scars of their injuries on it.
func face_of(id: int) -> Dictionary:
	return PersonLook.scarred(looks[id], scars.get(id, []))


func set_scars(id: int, now: Array) -> void:
	if scars.get(id, [0, 0, 0]) == now:
		return
	scars[id] = now
	if people.has(id) and looks.has(id):
		PersonLook.wear(people[id], face_of(id))
		if id == me:
			GearStage.own_look = face_of(id)


## The body in a suit, with the face its player gave it, or else one of its own.
func _look_like(id: int) -> void:
	var rig := people[id]
	var body := body_of(id)
	rig.set_look("res://assets/character/%s.glb" % body, "res://assets/character/suit_dray_%s.glb" % body, _helmets.get(id, false))
	if looks.has(id):
		PersonLook.wear(rig, face_of(id))
		if id == me:
			GearStage.own_look = face_of(id)
	else:
		PersonFace.wear(rig, body, id)
	_clothed[id] = in_clothes(id) # nothing hangs on a new skeleton yet
	_clothe(id)


## Everyday clothes instead of the suit. Guns can be carried with them, armour and patches from elsewhere not.
func in_clothes(id: int) -> bool:
	return outfits.has(id) and outfits[id]["on"] and not _helmets.get(id, false) and not _armoured.get(id, false)


## From whoever knows what armour people have on.
func set_armoured(id: int, on: bool) -> void:
	_armoured[id] = on
	if people.has(id) and in_clothes(id) != _clothed.get(id, false):
		_clothe(id)


func _clothe(id: int) -> void:
	var on := in_clothes(id)
	var was: bool = _clothed.get(id, false)
	if not on and not was:
		return
	_clothed[id] = on
	if on != was:
		changing.emit(id) # what hangs on the suit comes off, and is put back as it should be now
	PersonClothes.wear(people[id], body_of(id), outfits[id] if on else null, looks.get(id, {}).get("hair", "") in PersonClothes.LONG_HAIR)


## Somebody changed how they look. A new body, or the first look of their own, needs all of it loaded again.
func _change_look(id: int, look: Dictionary) -> void:
	var was: Variant = looks.get(id)
	looks[id] = look
	if not people.has(id):
		return
	if was != null and was["body"] == look["body"]:
		PersonLook.wear(people[id], face_of(id))
		if id == me:
			GearStage.own_look = face_of(id)
		_clothe(id)
	else:
		changing.emit(id)
		_look_like(id)


func _base(id: int, kind: Dictionary) -> void:
	var site := BaseSite.create(kind["name"], Game.depth_under_base.bind(id))
	bases[id] = site
	nodes[id] = site
	_appeared[id] = _now()
	add_child(site)
	Game.follow(id, site)
	site.show_modules(kind["modules"])


func has_helmet_on(id: int) -> bool:
	return _helmets.get(id, false)


## The node in `nodes` is the floor they stand on; the person moves over it.
func _person(id: int) -> void:
	var floor_node := Node3D.new()
	var rig := PersonRig.new()
	floor_node.add_child(rig)
	add_child(floor_node)
	nodes[id] = floor_node
	people[id] = rig
	_look_like(id)
	rig.set_manner(id, Manners.Doing.NOTHING)
	_seat_riders()
	Game.follow_person(id, rig)
	rig.set_ground_probe(Game.floor_under.bind(id))
	var hands := PersonHands.new()
	hands.rig = rig
	rig.add_child(hands)
	_tools[id] = hands
	hands.wear_slate(own_slate.call() if id == me and own_slate.is_valid() else UiWristSlate.new().screen_only())


func _on_state(id: int, state: Dictionary) -> void:
	if _coming.has(id):
		_coming[id].append(_on_state.bind(id, state))
		return
	if people.has(id) and state["person"] != null:
		_dress(id, state["person"])
	elif crates.has(id):
		_light(id, crates[id])
	elif rovers.has(id):
		_light(id, rovers[id])
	if ships.has(id) and state["ship"] != null:
		ships[id].apply_visible(state["ship"])
		_wick(id, state["ship"]["dimmed"])
		if Game.has_preview("life"):
			_outside_lights(id, state["ship"])


## The ones on the wings blink as long as the ship is there, and those underneath shine while it stands on its
## lift engines with the legs out. Only changes are passed on: a wrecked ship's lights are put out elsewhere.
func _outside_lights(id: int, ship: Dictionary) -> void:
	var landing: bool = ship["gear"] > 0.1 and ship["lift"] > 0.02
	if not _landing.has(id):
		ships[id].set_lights(&"nav", true)
	if _landing.get(id) != landing:
		ships[id].set_lights(&"landing", landing)
	_landing[id] = landing


## The rod glows as the lights go out. While they come back it is spent, wherever the ship is now.
func _wick(id: int, dimmed: float) -> void:
	var was: float = _dimmed.get(id, dimmed)
	_dimmed[id] = dimmed
	if dimmed != was:
		ships[id].set_wick(dimmed if dimmed > was else 0.0)


func _dress(id: int, body: Dictionary) -> void:
	var rig := people[id]
	if _helmets.get(id) != body["helmet_on"]:
		_helmets[id] = body["helmet_on"]
		rig.set_helmet(body["helmet_on"])
		_clothe(id)
	rig.light_layer = ShipModel.INSIDE_LAYER if Game.ship_of(id) >= 0 else ShipModel.OUTSIDE_LAYER
	if id != me: # your own follows your keys
		_tools[id].read(body.get("reading", false))
	_tools[id].show_tool(StringName(body["tool"]) if body["tool"] != null else &"", body["tool_on"])
	var crate: CargoCrate = crates.get(body["carrying"]) if body["carrying"] != null else null
	var unit: Variant = units.get(body["carrying"]) if body["carrying"] != null else null
	if is_instance_valid(unit):
		rig.set_hands(UnitLook.hand(unit, "left"), UnitLook.hand(unit, "right"))
	elif crate == null and not rovers.values().any(func(r: RoverModel) -> bool: return r.driver == rig):
		rig.set_hands(null, null)
	elif crate != null:
		var held := Transform3D(Basis(), IN_HANDS)
		rig.set_hands(held * crate.hand("left"), held * crate.hand("right"))


## Puts everyone who sits in a rover at the height of its seat, and the driver's hands on the wheel.
func _seat_riders() -> void:
	for who: int in riders:
		var rover: RoverModel = rovers.get(riders[who][0])
		if rover == null or not people.has(who):
			continue
		people[who].set_seat(rover.seat_height(riders[who][1]))
		if riders[who][1] == "seat_driver":
			rover.driver = people[who]


func _unseat(who: int) -> void:
	if not riders.has(who):
		return
	var rover: RoverModel = rovers.get(riders[who][0])
	riders.erase(who)
	if people.has(who):
		people[who].set_seat(0.0)
		if rover != null and rover.driver == people[who]:
			rover.driver = null


## The rover the player is in, or -1.
func ride(rover: int) -> void:
	for id: int in rovers:
		rovers[id].own = id == rover


func wears_helmet(id: int) -> bool:
	return _helmets.get(id, false)


## Rooms have lamps of their own. It is slow to change, so only when someone goes in or out.
func _light(id: int, node: Node3D) -> void:
	var inside: bool = Game.ship_of(id) >= 0
	if _lit.get(id) != inside:
		_lit[id] = inside
		ShipModel.light_inside(node, inside)


## Where this person's eyes are when seated, in the ship's own coordinates.
func eye(person: int, ship: int) -> Transform3D:
	var seat: String = seats.get(person, "pilot")
	return ships[ship].data.eye(seat) if ships.has(ship) else Transform3D(Basis(), Vector3(0, 3.2, -10))


func _remove(id: int) -> void:
	scenery.shut(places.get(id))
	places.erase(id)
	bases.erase(id)
	for key: String in seams.keys():
		if key.begins_with("%d/" % id):
			seams[key].queue_free()
			seams.erase(key)
	for key: String in locks.keys():
		if key.begins_with("%d/" % id):
			locks.erase(key)
	ships.erase(id)
	rovers.erase(id)
	prizes.erase(id)
	people.erase(id)
	players.erase(id)
	_tools.erase(id)
	seats.erase(id)
	if crates.has(id) and not _lit.get(id, false) and nodes.has(id):
		var at := nodes[id].global_position
		var near: Place = null
		for place: Place in places.values():
			if near == null or place.global_position.distance_to(at) < near.global_position.distance_to(at):
				near = place
		if near != null:
			unseen[id] = [goods.get(id, ""), near, near.global_transform.affine_inverse() * at]
	crates.erase(id)
	loads.erase(id)
	packs.erase(id)
	goods.erase(id)
	_appeared.erase(id)
	_lit.erase(id)
	_helmets.erase(id)
	looks.erase(id)
	scars.erase(id)
	outfits.erase(id)
	_armoured.erase(id)
	_clothed.erase(id)
	_dimmed.erase(id)
	_landing.erase(id)
	_coming.erase(id)
	if nodes.has(id):
		nodes[id].queue_free()
		nodes.erase(id)


func _on_event(event: Dictionary) -> void:
	match event["type"]:
		"Look" when event["who"] is int and event["look"] is Dictionary:
			_change_look(event["who"], event["look"])
		"Clothes" when event["who"] is int and event["outfit"] is Dictionary:
			outfits[event["who"]] = event["outfit"]
			if people.has(event["who"]):
				_clothe(event["who"])
		"PointChanged" when _coming.has(event["target"]):
			_coming[event["target"]].append(_on_event.bind(event))
		"PointChanged" when places.has(event["target"]):
			var settling := _now() - _appeared[event["target"]] < SETTLE_SECONDS
			places[event["target"]].set_point(event["point"], event["open"], 0.0 if settling else -1.0)
		"PointChanged" when bases.has(event["target"]):
			var settling := _now() - _appeared[event["target"]] < SETTLE_SECONDS
			bases[event["target"]].set_point(event["point"], event["open"], 0.0 if settling else -1.0)
		"BaseChanged" when bases.has(event["id"]):
			bases[event["id"]].show_modules(event["modules"])
		"PointChanged" when ships.has(event["target"]):
			var ship := ships[event["target"]]
			# Air and airlocks: see crates/tl-server/src/airlock.rs for the names.
			if ship.data.door(event["point"]).is_empty():
				locks["%d/%s" % [event["target"], event["point"]]] = [float(event["open"]), _now()]
			elif _now() - _appeared[event["target"]] < SETTLE_SECONDS:
				ship.set_group(ship.data.door(event["point"])["group"], event["open"])
			else:
				ship.set_door(event["point"], event["open"] > 0.5, Game.docked_door(event["target"]) == event["point"])
		"Seam" when places.has(event["target"]):
			_seam(event["target"], event["point"], event["state"])
		"Seated":
			seats[event["who"]] = event["seat"]
			_unseat(event["who"])
			if event["seat"] in ["seat_driver", "seat_passenger"] and not ships.has(event["ship"]):
				riders[event["who"]] = [event["ship"], event["seat"]]
				_seat_riders()
		"LeftSeat":
			seats.erase(event["who"])
			_unseat(event["who"])
		"CrateStrapped" when crates.has(event["id"]):
			crates[event["id"]].set_strapped(event["strapped"])
			if event.get("on") != null:
				loads[event["id"]] = event["on"]
			else:
				loads.erase(event["id"])


func _seam(place: int, point: String, state: Dictionary) -> void:
	var key := "%d/%s" % [place, point]
	if not seams.has(key):
		# Outposts have theirs in data/mining/seams.ron, and Vantry in the place's own file.
		var ore := Game.seam(places[place].place, point)
		for p: Dictionary in [ore] if ore.has("at") else places[place].points().filter(func(q: Dictionary) -> bool: return q["name"] == point):
			var rock := SeamRock.create(hash(point), ore)
			rock.position = Vector3(p["at"][0], p["at"][1], p["at"][2])
			rock.rotation = Vector3(deg_to_rad(p.get("tilt", 0.0)), deg_to_rad(p["yaw"]), 0.0)
			places[place].add_child(rock)
			seams[key] = rock
	if seams.has(key):
		seams[key].show_state(state)


func slate_of(id: int) -> UiWristSlate:
	return _tools[id].slate if _tools.has(id) else null


## The hand tool that somebody has out, or null.
func tool_of(id: int) -> HandTool:
	return _tools[id].tool if _tools.has(id) and _tools[id].tool != null and _tools[id].tool.visible else null


## Holds the tool of this player up while they aim, or keeps it pointed at what it works on.
func aim_tool(id: int, on: bool, outward := false) -> void:
	if _tools.has(id):
		_tools[id].outward = outward
		_tools[id].aiming = on


func _now() -> float:
	return Time.get_ticks_msec() / 1000.0


func _grey_ship() -> Node3D:
	var root := Node3D.new()
	_box(root, Vector3(7, 4, 24), Vector3.ZERO, Color("9a9ea0"))
	_box(root, Vector3(18, 0.4, 5), Vector3(0, 0, 4), Color("6a6a69"))
	_box(root, Vector3(2.4, 1.2, 3), Vector3(0, 2.2, -9), Color("232a2e"))
	return root


func _box(parent: Node3D, size: Vector3, at: Vector3, colour: Color) -> void:
	var mesh := BoxMesh.new()
	mesh.size = size
	var paint := StandardMaterial3D.new()
	paint.albedo_color = colour
	paint.roughness = 0.6
	mesh.material = paint
	var box := MeshInstance3D.new()
	box.mesh = mesh
	box.position = at
	parent.add_child(box)
