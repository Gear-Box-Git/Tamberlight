class_name CombatRoot
extends Node3D
## Ship fights on screen: rounds, hits, missiles, decoys, turrets and wrecks, the turret view, and
## the pilot's and gunners' buttons. Boot adds one. It does nothing until the server speaks of combat.

## Rounds are drawn this long, seconds of flight.
const STREAK := 0.022
## The same words are not said again within this time, milliseconds.
const REPEAT := 15000
## Of soot that still glows.
const EMBER := Color(3.2, 0.9, 0.14)

var ui: UiRoot
var entities: Node3D
var sparks := CombatSparks.new()
var fires := CombatFires.new()
var clamps := CombatClamps.new()
var nets := CombatNets.new()
var wounds := CombatWounds.new()
## When work on the hull within reach was last seen to go on, in `Time.get_ticks_msec`. CabinSound asks.
var worked_outside := -1000000
## Missile id to the time since its last puff of trail.
var missiles: Dictionary[int, float] = {}
## The combat part of what the game says about us. Empty while there is none.
var state := {}
var _where: Dictionary[int, Vector3] = {}
var _vel: Dictionary[int, Vector3] = {}
var _turrets: Dictionary[int, Array] = {}
var _origin: Array = []
var _spit := 0.0
var _quiet := 0.0
var _edge := ShaderMaterial.new()
## The last "Look" of each ship, and the ones whose model has it on.
var _looks: Dictionary[int, Dictionary] = {}
var _dead: Dictionary[int, bool] = {}
var _told := {} # words to when they were last said
var _blocks := BlockKeys.new()


func _init(root: UiRoot, all: Node3D) -> void:
	ui = root
	entities = all
	add_child(sparks)
	add_child(fires)
	add_child(clamps)
	add_child(nets)
	add_child(wounds)
	clamps.root = self
	nets.root = self
	_edge.shader = preload("res://combat/shaders/edge.gdshader")


func _ready() -> void:
	Game.combat.connect(on_news)
	Game.origin_moved.connect(_on_origin)
	Game.spawned.connect(func(id: int, info: Dictionary) -> void:
		if info["kind"]["type"] == "Missile":
			missiles[id] = 0.0
			var at: Vector3 = Game.transform_of(id).origin
			var us: int = state.get("ship", -1)
			var ours: bool = us >= 0 and at.distance_to(Game.transform_of(us).origin) < 60.0
			_sound("combat/missile_launch", at, us if ours else -1))
	Game.despawned.connect(func(id: int) -> void:
		missiles.erase(id)
		_where.erase(id)
		_vel.erase(id)
		_looks.erase(id)
		_dead.erase(id)
		_turrets.erase(id))
	Game.disconnected.connect(func(_why: String) -> void:
		sparks.clear()
		_looks.clear()
		_dead.clear()
		nets.clear()
		missiles.clear())


func _process(dt: float) -> void:
	state = ui.state.combat if ui.state.connected else {}
	_origin = Game.true_place(Vector3.ZERO)
	nets.step()
	clamps.step(dt) # also for people outside, who have no reports
	_put_scars()
	if state.is_empty():
		return
	for id: int in entities.ships.keys() + missiles.keys():
		var at: Vector3 = Game.transform_of(id).origin
		if _where.has(id) and dt > 0.0:
			_vel[id] = _vel.get(id, Vector3.ZERO).lerp((at - _where[id]) / dt, 0.5)
		_where[id] = at
	for id: int in missiles:
		_trail(id, dt)
	_turn_turrets()
	_show_up()
	_wrecks(dt)
	_rooms(dt)
	_alarm(dt)
	_buttons()


## The game moved everything it draws; what we remember in drawn positions moves the same way.
func _on_origin() -> void:
	var now: Array = Game.true_place(Vector3.ZERO)
	if _origin.is_empty() or _origin[0] != now[0]:
		sparks.clear()
		_where.clear()
	else:
		var by := Vector3(_origin[1] - now[1], _origin[2] - now[2], _origin[3] - now[3])
		sparks.shift(by)
		for id in _where:
			_where[id] += by
	_origin = now


func on_news(e: Dictionary) -> void:
	if e["type"] == "Look": # it may come before the ship itself does
		e["new"] = true
		_looks[e["ship"]] = e
		return
	if e["type"] == "Prize":
		clamps.on_news(e)
		return
	if nets.on_news(e):
		return
	if e.has("ship") and not _where.has(e["ship"]):
		return # not placed here yet
	match e["type"]:
		"Fired": _fired(e)
		"Hit": _hit(e)
		"Happened": _happened(e)
		"Decoy": _decoy(e["ship"])
		"Says": ui.state.said.emit({"who": e["who"], "text": e["text"], "kind": "speech", "channel": "Radio"})
		"Away", "Sold": ui.state.notice.emit(e["text"], e["tone"])
		"MissileGone":
			if missiles.has(e["id"]):
				var at: Vector3 = Game.transform_of(e["id"]).origin
				if e["burst"]:
					sparks.flash(at, _vel.get(e["id"], Vector3.ZERO) * 0.1, 0.5, 9.0, CombatSparks.ORANGE)
					sparks.burst(at, Vector3.ZERO, 24, 90.0, 0.8, CombatSparks.YELLOW)
					_sound("combat/blast", at)


func _fired(e: Dictionary) -> void:
	var ship: Transform3D = Game.transform_of(e["ship"])
	var muzzle: Vector3 = ship * _muzzle(e["ship"], e["gun"], e["at"], e["ways"][0])
	var drift: Vector3 = _vel.get(e["ship"], Vector3.ZERO)
	var size: float = e["size"]
	var colour := CombatSparks.STUN if e["kind"] == "stunner" else CombatSparks.YELLOW
	for way: Vector3 in e["ways"]:
		var to := (ship.basis * way).normalized()
		if e["speed"] > 0.0:
			var speed: float = e["speed"]
			sparks.dash(muzzle + to * speed * STREAK, drift + to * speed, _until_hit(muzzle, to, e) / speed, speed * STREAK, 0.05 + 0.06 * size, colour)
		else:
			sparks.beam(muzzle, muzzle + to * _until_hit(muzzle, to, e), 0.06 + 0.08 * size, Color(4.5, 1.6, 0.6))
	sparks.flash(muzzle, drift, 0.07, 0.8 + size, colour)
	_sound("combat/beam" if e["kind"] == "beam" else "combat/gun", muzzle, e["ship"])


## The gun's end, in the ship's axes: from its turret's model if it has one.
func _muzzle(ship: int, gun: String, at: Vector3, way: Vector3) -> Vector3:
	var model: ShipModel = entities.ships.get(ship)
	if model != null and model.has_method("turret_muzzle"):
		var end: Variant = model.call("turret_muzzle", gun)
		if end is Transform3D:
			return end.origin
	return at + way * 1.4


## Metres a round goes before something drawn stops it, so rounds never fly on through a ship. The
## server decides what is really hit and says so.
func _until_hit(from: Vector3, way: Vector3, e: Dictionary) -> float:
	var best: float = e["range"]
	for id: int in entities.ships:
		if id == e["ship"]:
			continue
		var model: ShipModel = entities.ships[id]
		var there := model.global_position
		if e["speed"] > 0.0:
			there += (_vel.get(id, Vector3.ZERO) - _vel.get(e["ship"], Vector3.ZERO)) * from.distance_to(there) / e["speed"]
		var along := (there - from).dot(way)
		if along > 0.0 and (from + way * along).distance_to(there) < model.data.length * 0.22:
			best = minf(best, along)
	return best


func _hit(e: Dictionary) -> void:
	var ship: Transform3D = Game.transform_of(e["ship"])
	var at: Vector3 = ship * e["at"]
	var drift: Vector3 = _vel.get(e["ship"], Vector3.ZERO)
	var out := (at - ship.origin).normalized()
	var big := clampf(sqrt(e["damage"] / 30.0), 0.4, 4.0)
	match e["on"]:
		"Shield":
			sparks.flash(at, drift, 0.22, 2.6 * big, CombatSparks.STUN if e["kind"] == "stunner" else CombatSparks.SHIELD)
		"Armour":
			sparks.flash(at, drift, 0.12, 1.3 * big, CombatSparks.WHITE)
			sparks.burst(at, drift, int(5 * big), 45.0, 0.5, CombatSparks.YELLOW, out)
		_:
			sparks.flash(at, drift, 0.18, 1.8 * big, CombatSparks.ORANGE)
			sparks.burst(at, drift, int(9 * big), 40.0, 0.9, CombatSparks.ORANGE, out)
	var mine: bool = e["ship"] == state.get("ship", -1)
	_sound("combat/shield_hit" if e["on"] == "Shield" else "combat/hull_hit", at, e["ship"] if mine else -1)


func _happened(e: Dictionary) -> void:
	if e["what"] == "FuseBlew" and e["ship"] == state.get("ship", -1):
		_sound("combat/fuse", Vector3.ZERO, e["ship"])
	if e["what"] == "Exploded":
		var at: Vector3 = Game.transform_of(e["ship"]).origin
		var drift: Vector3 = _vel.get(e["ship"], Vector3.ZERO)
		sparks.flash(at, drift, 1.4, 60.0, CombatSparks.YELLOW)
		sparks.flash(at, drift, 0.3, 140.0, CombatSparks.WHITE)
		sparks.burst(at, drift, 110, 160.0, 3.0, CombatSparks.ORANGE)
		sparks.burst(at, drift, 60, 60.0, 5.0, CombatSparks.YELLOW)
		_sound("combat/blast", at)
	# Holes and fires have a warning of their own that stays up.
	if not e["text"].begins_with("Hole in") and not e["text"].begins_with("Fire in") and e["text"] != "" and e["ship"] == state.get("ship", -1) and Time.get_ticks_msec() - _told.get(e["text"], -REPEAT) >= REPEAT:
		_told[e["text"]] = Time.get_ticks_msec()
		ui.state.notice.emit(e["text"], e["tone"])


func _decoy(ship: int) -> void:
	var at: Transform3D = Game.transform_of(ship)
	for i in 6:
		var way := at.basis * Vector3(randf_range(-1, 1), randf_range(-1.2, -0.3), 1).normalized()
		sparks.flash(at.origin + way * 8.0, _vel.get(ship, Vector3.ZERO) + way * randf_range(20, 45), randf_range(1.2, 2.2), 2.4, CombatSparks.WHITE)
	_sound("combat/decoy", at.origin, ship)


func _trail(id: int, dt: float) -> void:
	missiles[id] += dt
	var at: Vector3 = Game.transform_of(id).origin
	var vel: Vector3 = _vel.get(id, Vector3.ZERO)
	sparks.flash(at, vel, 0.05, 1.6, CombatSparks.WHITE)
	if missiles[id] > 0.02:
		missiles[id] = 0.0
		sparks.flash(at - vel.normalized() * 1.5, vel * 0.02, 0.9, 0.8, CombatSparks.ORANGE)


func _turn_turrets() -> void:
	for id: int in entities.ships:
		var model: ShipModel = entities.ships[id]
		if not model.has_method("aim_turret"):
			continue
		var now: Dictionary = Game.turrets_of(id)
		if id == state.get("ship", -1) and state.get("eye") != null:
			now[state["eye"]["gun"]] = gun_way() # our own hands, without the wait
		for gone: String in _turrets.get(id, []):
			if not now.has(gone):
				model.call("aim_turret", gone, null)
		for gun: String in now:
			model.call("aim_turret", gun, now[gun])
		_turrets[id] = now.keys()


## The glass picks out what the scanner has found, or a ship in shadow is black on black.
func _show_up() -> void:
	for c: Dictionary in state["contacts"]:
		var model: ShipModel = entities.ships.get(c["id"])
		if model == null or model.has_meta("picked_out"):
			continue
		model.set_meta("picked_out", true)
		for part: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
			part.material_overlay = _edge


## Puts the marks on the models of the ships they belong to.
func _put_scars() -> void:
	for id in _looks:
		var model: ShipModel = entities.ships.get(id)
		if not _looks[id].get("new", false) or model == null:
			continue
		_looks[id].erase("new")
		var scars: CombatScars = model.get_node_or_null("Scars")
		var first := scars == null
		if first:
			if _looks[id]["marks"].is_empty() and _looks[id].get("bare", []).is_empty():
				continue
			scars = CombatScars.new()
			scars.name = "Scars"
			model.add_child(scars)
		scars.show_look(_looks[id], first and _looks[id]["marks"].size() > 2)


## A place on a ship that somebody has shot, or anywhere on her if nobody has. Drawn world.
func _sore(id: int, model: ShipModel) -> Vector3:
	var marks: Array = _looks.get(id, {}).get("marks", [])
	if marks.is_empty():
		return model.global_transform * (Vector3(randf_range(-0.1, 0.1), randf_range(-0.04, 0.05), randf_range(-0.4, 0.4)) * model.data.length)
	return model.global_transform * (marks.pick_random()["at"] * Vector3(0.7, 0.7, 0.9))


## Hurt ships smoke from where they were hit. Dead ones spit sparks and go dark, so anyone can see it.
func _wrecks(dt: float) -> void:
	_spit -= dt
	if _spit > 0.0:
		return
	_spit = randf_range(0.08, 0.25)
	for id: int in _looks:
		var hull: float = _looks[id]["hull"]
		if hull < 0.5 and entities.ships.has(id) and not (id == state["ship"] and entities.ships[id].is_aboard()):
			var thick := remap(hull, 0.5, 0.0, 0.1, 0.4)
			var way := Vector3(randfn(0, 1), randfn(0, 1), randfn(0, 1)) * 1.5
			sparks.smoke(_sore(id, entities.ships[id]), _vel.get(id, Vector3.ZERO) * 0.97 + way, randf_range(1.5, 3.0), randf_range(0.6, 1.3), Color(0.16, 0.15, 0.14, thick))
	for c: Dictionary in state.get("contacts", []):
		if c["status"] == "Disabled" and entities.ships.has(c["id"]):
			var model: ShipModel = entities.ships[c["id"]]
			sparks.burst(_sore(c["id"], model), _vel.get(c["id"], Vector3.ZERO), 5, 14.0, 1.0, CombatSparks.YELLOW)


	var dead := {state["ship"]: state["status"] != "Working"}
	for c: Dictionary in state["contacts"]:
		dead[c["id"]] = c["status"] != "Working"
	for id: int in dead:
		if entities.ships.has(id) and _dead.get(id, false) != dead[id]:
			_dead[id] = dead[id]
			for g: StringName in entities.ships[id].light_groups():
				entities.ships[id].set_lights(g, dead[id] if g == ShipModel.ALARM else not dead[id])


static func _any_way() -> Vector3:
	return Vector3(randfn(0, 1), randfn(0, 1), randfn(0, 1)).normalized()


## Fire and smoke in the rooms of the ship we are in, where we can see them.
func _rooms(dt: float) -> void:
	var model: ShipModel = entities.ships.get(state["ship"])
	if model == null or not model.is_aboard():
		fires.put_out()
		wounds.show_state({}, null, [])
		return
	wounds.show_state(state, model, _looks.get(state["ship"], {}).get("marks", []))
	fires.show_rooms(state["rooms"], model.global_transform)
	var drift: Vector3 = _vel.get(state["ship"], Vector3.ZERO)
	var up := model.global_basis.y
	for i in state["rooms"].size():
		var r: Dictionary = state["rooms"][i]
		var half: Vector3 = r["half"]
		var some := func(low: float, high: float) -> Vector3: return model.global_transform * (r["at"] + half * Vector3(randf_range(-0.8, 0.8), randf_range(low, high), randf_range(-0.8, 0.8)))
		var fire: float = r["fire"]
		if fire > 0.02:
			# Embers drift up on the hot air and go out. Smoke climbs from the flames and spreads under the ceiling.
			for n in _count(fire * 9.0 * dt):
				var from: Variant = fires.flame_of(i)
				if from != null:
					sparks.dash(model.global_transform * from, drift + up * randf_range(0.5, 1.3) + _any_way() * 0.35, randf_range(0.5, 1.2), 0.022, 0.006, EMBER)
			for n in _count(fire * 16.0 * dt):
				var from: Variant = fires.flame_of(i)
				if from != null:
					var room_up: float = r["at"].y + half.y - from.y - 0.25
					var life := randf_range(1.3, 2.0)
					sparks.smoke(model.global_transform * from, drift + up * maxf(room_up, 0.1) / life + _any_way() * 0.12, life, 0.2, Color(0.07, 0.06, 0.055, 0.5))
			for n in _count(fire * 7.0 * dt):
				var from: Variant = fires.flame_of(i)
				if from != null:
					var flat := _any_way().slide(up) * 0.5
					sparks.smoke(model.global_transform * Vector3(from.x, r["at"].y + half.y - 0.25, from.z), drift + flat, randf_range(2.0, 3.5), 0.4, Color(0.09, 0.08, 0.075, 0.45))
		var smoke: float = r["smoke"]
		if smoke > 0.03:
			for n in _count(smoke * 20.0 * dt):
				sparks.smoke(some.call(0.0, 0.8), drift + up * 0.05, randf_range(2.5, 4.5), 0.45, Color(0.2, 0.19, 0.18, 0.35 + 0.5 * smoke))
		if r["breach"] and r["air"] > 0.05:
			# Whatever air is left goes out through the hole, and takes the smoke with it.
			var hole: Vector3 = model.global_transform * wounds.hole_of(i, r)["at"]
			for n in _count(14.0 * dt):
				var from: Vector3 = some.call(-0.6, 0.8)
				var way := (hole - from) * 2.2
				sparks.dash(from, drift + way, 0.42, 0.4, 0.012, Color(1.2, 1.4, 1.6))

	for at: Vector3 in wounds.sparking():
		if randf() < 1.3 * dt:
			sparks.flash(at, drift, 0.06, 0.5, CombatSparks.WHITE)
			sparks.burst(at, drift, 7, 2.2, 0.7, CombatSparks.YELLOW)
			var director := AudioDirector.current
			if director and director.ships.has(state["ship"]):
				var loud := AudioMix.air_gain(AudioMix.SEA_AIR * director.ships[state["ship"]].room_air)
				if loud > 0.01:
					director.play_at("combat/fuse", at, AudioMix.to_db(loud) - 16.0, 0.15)


## So many this frame, where `n` is seldom a whole number.
static func _count(n: float) -> int:
	return int(n) + int(randf() < fmod(n, 1.0))


# The player's hands

func _buttons() -> void:
	if ui.controls.blocked or ui.controls.context != "station":
		_blocks.let_go() # a screen takes these keys itself
	else:
		move_block(_blocks.step(ui.controls, state))
	if ui.controls.blocked:
		return
	# A patrol waits for an answer, which these same keys give.
	var law: bool = ui.state.fight.get("stopped", false) and state["role"] == "Pilot"
	if not law and Input.is_action_just_pressed("next_target") or Input.is_action_just_pressed("gun_target") or Input.is_action_just_pressed("seat_target"):
		_mark(_next(true))
	elif state["target"] == null and state["role"] in ["Pilot", "Gunner"] and (Input.is_action_just_pressed("fire") or Input.is_action_just_pressed("gun_fire")):
		var near := _next()
		if near >= 0:
			_mark(near)
	# The missile button works the clamps when there is nothing to fire at.
	var clamp: Variant = state.get("clamp")
	if law:
		pass
	elif state["role"] == "Pilot" and Input.is_action_just_pressed("missile") and (clamp == "ready" or clamp == "held" and not _fighting()):
		Game.ship_order({"type": "Clamp" if clamp == "ready" else "LetGo"})
	# One button for both: whichever is locked, the quick ones first.
	elif Input.is_action_just_pressed("missile") and state["missiles"] + state.get("tubes", 0) > 0:
		Game.ship_order({"type": "Torpedo" if tube_next(state) else "Missile"})
	if Input.is_action_just_pressed("seat_torpedo") and state.get("tubes", 0) > 0:
		Game.ship_order({"type": "Torpedo"})
	if Input.is_action_just_pressed("seat_load") and state.get("load") != null:
		Game.ship_order({"type": "Order", "value": {"type": "Start", "value": {"type": "LoadTube", "value": state["load"]}}})
	elif Input.is_action_just_pressed("seat_load") and state["role"] == "Engineer" and state.get("fix") != null and state["doing"] == null:
		Game.ship_order({"type": "FixHere"})
	if not law and Input.is_action_just_pressed("decoy") or (Input.is_action_just_pressed("seat_decoy") and state["role"] == "Scanner"):
		Game.ship_order({"type": "Decoy", "value": best_decoy(state)})
	if not law and Input.is_action_just_pressed("fight_power") and CombatHud.sets_power(state):
		Game.ship_order({"type": "Order", "value": {"type": "Preset", "value": "Work" if state.get("preset") == "Fight" else "Fight"}})
	if (Input.is_action_just_pressed("seat_turret") or Input.is_action_just_pressed("gun_next")) and state.get("next_turret") != null:
		Game.ship_order({"type": "Order", "value": {"type": "Turret", "value": state["next_turret"]["order"]}})


## Sends what a block key asked for, and says what comes of it, since the seat shows no blocks.
func move_block(asked: Dictionary) -> void:
	if asked.has("order"):
		ui.link.ship_order({"type": "Order", "value": asked["order"]})
		ui.state.notice.emit(BlockKeys.told(state, asked["id"], asked["add"]), "")
	elif asked.has("why"):
		ui.state.notice.emit(asked["why"], "attention")


## Jammed flaps and lost heat tiles within reach of somebody outside, for the prompts.
func outside_work(feet: Vector3) -> Array:
	var out := []
	for id: int in _looks:
		if not entities.ships.has(id) or _looks[id].get("mend", []).is_empty() or entities.ships[id].is_aboard():
			continue
		var ship: Transform3D = entities.ships[id].global_transform
		var up := ship.basis.y.normalized()
		var at := ship.affine_inverse() * (feet + up * 0.9) # the middle of the body, as the server has it
		for m: Dictionary in _looks[id]["mend"]:
			var near := at.clamp(m["at"] - m["half"], m["at"] + m["half"])
			if at.distance_to(near) > m["reach"]:
				continue
			var words: String = m["text"]
			var done: float = entities.locks.get("%d/%s" % [id, m["point"]], [0.0, 0.0])[0]
			if done > 0.0: worked_outside = Time.get_ticks_msec()
			if done > 0.0: words = "Stay by it, %d%% done" % roundi(done * 100.0)
			var there := ship * near
			out.append({"at": there - up * (there - feet).dot(up), "reach": m["reach"] + 0.5, "text": words,
				"action": {"type": "Interact", "target": id, "point": m["point"]}, "why": {"NoSpace": "There are no patches left aboard.", "Gone": "That is done already."}})
	return out


## Whether the marked ship is one to shoot at.
func _fighting() -> bool:
	return state["contacts"].any(func(c: Dictionary) -> bool: return c["id"] == state["target"] and c["status"] == "Working" and not c.get("prize", false))


## Whether the pilot's missile button lets go a torpedo.
static func tube_next(s: Dictionary) -> bool:
	return s.get("tubes", 0) > 0 and (s["missiles"] == 0 or (s["lock"] < 1.0 and s["tube_lock"] >= 1.0))


func _mark(id: int) -> void:
	Game.ship_order({"type": "Target", "value": id if id >= 0 else null})


## The raider nearest the middle of the view, or the one after it if that is marked already.
func _next(honest_too := false) -> int:
	var cam := get_viewport().get_camera_3d()
	var all: Array = state["contacts"].filter(func(c: Dictionary) -> bool: return (c["raider"] or c.get("foe", false)) and c["status"] != "Destroyed")
	if all.is_empty():
		all = state["contacts"].filter(func(c: Dictionary) -> bool: return c.get("wanted", false) and c["status"] != "Destroyed")
	if all.is_empty() and honest_too: # only when asked for by name, so that nobody fires on one by mistake
		all = state["contacts"].filter(func(c: Dictionary) -> bool: return (c.get("trader", false) or c.get("patrol", false)) and c["status"] == "Working" or c.get("prize", false))
	if cam == null or all.is_empty():
		return -1
	var off := func(c: Dictionary) -> float: return (-cam.global_basis.z).angle_to(c["position"] - cam.global_position)
	all.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return off.call(a) < off.call(b))
	if all[0]["id"] == state["target"] and all.size() > 1:
		return all[1]["id"]
	return all[0]["id"]


## What fools the nearest missile. With none coming, whichever there is most of.
static func best_decoy(s: Dictionary) -> String:
	var near: Array = s["incoming"].filter(func(m: Dictionary) -> bool: return m["answer"] != null)
	near.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a["far"] < b["far"])
	if not near.is_empty():
		return near[0]["answer"]
	var most := "Flare"
	for k: String in s["decoys"]:
		if s["decoys"][k] > s["decoys"][most]:
			most = k
	return most


## Where the turret this player works should point, in the ship's axes.
func gun_way() -> Vector3:
	return Basis.from_euler(Vector3(ui.controls.gun_pitch, ui.controls.gun_yaw, 0)) * Vector3.FORWARD


## The gunner's eyes, just above the turret, in the drawn world.
func gunner_view() -> Transform3D:
	var ship: Transform3D = Game.transform_of(state["ship"])
	var eye: Dictionary = state["eye"]
	var turn := Basis.from_euler(Vector3(ui.controls.gun_pitch, ui.controls.gun_yaw, 0))
	return ship * Transform3D(turn, eye["at"] + eye["up"] * 1.7 + turn.z * 1.2)


func is_gunning() -> bool:
	return not state.is_empty() and state["eye"] != null


## `of` is the ship it belongs to. Our own is heard through the hull; anything else only through air.
func _sound(id: String, at: Vector3, of := -1) -> void:
	var director := AudioDirector.current
	if director == null or not SoundBank.shared().has(id):
		return
	if of >= 0 and of == state.get("ship", -1):
		director.play(id)
		return
	# Things that are not ships are in the air outside, not in the cabin's.
	var out: int = of if director.ships.has(of) else state.get("ship", -1)
	var there: float = director.ships[out].density if director.ships.has(out) else director.air_here
	var loud := AudioMix.outside_gain(director.air_here, there)
	if loud > 0.01:
		director.play_at(id, at, AudioMix.to_db(loud))


## Repeats while a missile is on its way. Everybody aboard hears it.
func _alarm(dt: float) -> void:
	_quiet -= dt
	if not state["incoming"].is_empty() and _quiet <= 0.0 and AudioDirector.current != null:
		_quiet = 1.8
		AudioDirector.current.play("alarm/missile")
