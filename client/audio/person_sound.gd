class_name PersonSound
extends SoundPart
## Feet, breath, helmets and hands, of the player and everyone near. Steps come from the drawn
## skeleton (`PersonRig.footfall`), so they fall exactly when and where a foot does.

const EARSHOT := 22.0
## How many people are heard at once, nearest first, the player always among them.
const MOST := 7
## The player's own noises are this much quieter, decibels.
const OWN := -3.0
const SILENT := -100.0
## Seconds after someone comes near in which nothing about them counts as a change.
const SETTLE := 1.0
const RUNG := 0.3
const JETS := 1.2
const HEADS := ["Beam", "Patch", "Scan", "Cutter", "Drill", "Med"]
enum { STAND, CROUCH, FALL, CLIMB, SWIM, FLOAT, SEATED }

## Floors by ship and room, read off the models. "" is every other room. Ships not here are plain deck.
const DECKS := {
	"arc_44": {"": "grate"}, "pick": {"": "grate"}, "relay": {"": "grate"},
	"tern": {"engineer": "grate"}, "magpie": {"engine": "grate", "lobby": "grate", "mess": "wood", "cockpit": "wood"},
	"commons": {"gallery": "grate", "engine": "grate", "stores": "grate", "suits": "grate", "mess": "tile", "wash": "tile", "clinic": "tile", "shop": "wood"},
	"drudge": {"engineers_bay": "grate", "ore_hold": "grate", "workshop": "grate", "lobby": "grate", "cab": "grate"},
	"meridian": {"engine_room": "grate"}, "slow_lorry": {"stair": "grate", "engine_hall": "grate"}, "stray": {"cabin": "grate"},
	"evensong": {"": "wood", "works": "deck", "hold": "deck"}, "linnet": {"": "wood", "works": "deck"},
	"nocturne": {"": "wood", "works": "deck", "hold": "deck", "clinic": "tile", "galley": "tile", "garden": "tile"},
	"conger": {"": "concrete"}, "fry": {"": "concrete"}, "shoal": {"": "concrete"},
}
## Floors that are not concrete, by place, in its own metres. The first box that holds the foot counts.
const FLOORS := {
	"corrin_hangar": [
		[AABB(Vector3(23, -0.5, 13), Vector3(8, 3.6, 15)), "deck"],
		[AABB(Vector3(-23, 2.7, -34), Vector3(46, 6, 67)), "grate"]],
	"corrin_hall": [
		[AABB(Vector3(8.2, -0.5, 12.0), Vector3(7, 2.8, 12)), "wood"],
		[AABB(Vector3(8.2, 1.0, 24.0), Vector3(7, 2.8, 12)), "wood"],
		[AABB(Vector3(-10.5, -1.0, -48.5), Vector3(26, 16, 97)), "stone"]],
	"sill_camp": [
		[AABB(Vector3(-32, -0.5, -22), Vector3(22, 4, 12)), "tile"],
		[AABB(Vector3(12, -0.5, -38), Vector3(12, 4, 10)), "tile"],
		[AABB(Vector3(-34, -0.5, -38), Vector3(46, 5, 16)), "wood"],
		[AABB(Vector3(26, -0.5, -20), Vector3(10, 4, 8)), "wood"]],
	"vantry_hall": [
		[AABB(Vector3(36, -0.5, -68), Vector3(42, 3, 27)), "stone"]],
	"vantry": [
		[AABB(Vector3(62.8, 0, 2.3), Vector3(12, 4.5, 7.5)), "tile"],
		[AABB(Vector3(35.8, -0.3, -2.9), Vector3(65, 5, 5.8)), "stone"],
		[AABB(Vector3(24, -0.3, 52), Vector3(20.2, 1, 2.6)), "grate"],
		[AABB(Vector3(44.2, -0.3, 43), Vector3(24, 8, 23)), "dust"],
		[AABB(Vector3(20.9, -0.3, -66), Vector3(3.8, 0.6, 42)), "grate"],
		[AABB(Vector3(20.9, -0.3, 24), Vector3(3.8, 0.6, 42)), "grate"],
		[AABB(Vector3(20.9, -0.3, 92), Vector3(3.8, 0.6, 38)), "grate"]],
	"corrin_yards": [
		[AABB(Vector3(-22, -0.5, 11), Vector3(44, 12.0, 28)), "stone"],
		[AABB(Vector3(-108, 0, 10), Vector3(18, 4, 9)), "tile"],
		[AABB(Vector3(-52, 0, -33), Vector3(28, 6, 24)), "wood"],
		[AABB(Vector3(-52, 1, -170), Vector3(162, 39, 125)), "grate"]],
}


## Someone near enough to hear.
class Near:
	var id := -1 ## -1 for residents, whom the server does not know.
	var rig: Node3D
	var ship := -1
	var age := 0.0
	var stance := -1
	var at := Vector3.ZERO
	var vel := Vector3.ZERO
	var went := Vector3.ZERO ## `vel` a moment ago, while floating.
	var drop := 0.0 ## Downward speed a moment ago, metres a second.
	var climbed := 0.0
	var stroke := 0.0
	var pushed := 0.0 ## Its smoothed change of speed while floating, m/s².
	var puffed := 0.0 ## Seconds until the jets are heard again.
	var quiet := 0.0 ## Seconds in which steps are part of a landing already heard.
	var down := false
	var helmet: Variant
	var holding := false
	var tool: Variant
	var loop: LoopLayer
	var loop_id := ""


var effort := 0.0
var _near: Array[Near] = []
var _bodies: Dictionary[int, Dictionary] = {} # PersonVisible, by id
var _me := -1
var _look := 0.0
var _harness := 0.0
var _heard: Node


func on_event(e: Dictionary) -> void:
	var into: bool = e.get("type") == "Seated"
	if not into and e.get("type") != "LeftSeat":
		return
	for n in _near:
		if n.id == int(e["who"]) and n.age > SETTLE:
			n.ship = int(e["ship"])
			_play(n, "use/seat_in" if into else "use/seat_out", _hips(n))
			_harness = 0.6 if into and n.id == _me else 0.0


func forget() -> void:
	for n in _near:
		_leave(n)
	_near.clear()
	_bodies.clear()
	_me = -1
	_harness = 0.0
	effort = 0.0


func hear(dt: float, me: Dictionary) -> void:
	if director.stage == null or not me.has("id"):
		return
	_me = me["id"]
	if _heard != director._game:
		_heard = director._game
		_heard.connect("state_changed", _on_state)
	_look -= dt
	if _look <= 0.0:
		_look = 0.3
		_look_round()
	var mine: Near
	for n in _near:
		if is_instance_valid(n.rig):
			_follow(n, dt)
			if n.id == _me:
				mine = n
	if _harness > 0.0:
		_harness -= dt
		if _harness <= 0.0:
			director.play("use/harness", OWN)
	_breathe(mine, me, dt)


func _on_state(id: int, state: Dictionary) -> void:
	if state.get("person") is Dictionary:
		_bodies[id] = state["person"]


## Finds who is near, nearest first.
func _look_round() -> void:
	var camera := get_viewport().get_camera_3d()
	if camera == null:
		return
	var ear := camera.global_position
	var found: Array[Array] = []
	var people: Dictionary = director.stage.people
	for id: int in people:
		var away: float = 0.0 if id == _me else people[id].global_position.distance_to(ear)
		if away < EARSHOT:
			found.append([away, id, people[id]])
	for place: Place in director.stage.places.values():
		if place.residents:
			for rig: Node3D in place.residents.get_children():
				var away := rig.global_position.distance_to(ear)
				if away < EARSHOT and not rig.is_queued_for_deletion():
					found.append([away, -1, rig])
	found.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
	found.resize(mini(found.size(), MOST))
	var now: Array[Near] = []
	for f in found:
		var old := _near.filter(func(n: Near) -> bool: return is_instance_valid(n.rig) and n.rig == f[2])
		now.append(old[0] if old else _meet(f[1], f[2]))
	for n in _near:
		if n not in now:
			_leave(n)
	_near = now
	for id: int in _bodies.keys():
		if not people.has(id):
			_bodies.erase(id)


func _meet(id: int, rig: Node3D) -> Near:
	var n := Near.new()
	n.id = id
	n.rig = rig
	n.at = rig.position
	n.stance = rig.get_stance()
	n.down = rig.is_down()
	rig.connect("footfall", _on_footfall.bind(n))
	return n


func _leave(n: Near) -> void:
	if is_instance_valid(n.rig):
		n.rig.disconnect("footfall", _on_footfall)
		_stop_loop(n)


func _on_footfall(_left: bool, at: Vector3, force: float, n: Near) -> void:
	if n.quiet > 0.0 or n.age < 0.1:
		return
	# Feet pushed against a wall are now and then said to land metres up it.
	if absf(n.rig.to_local(at).y) > 0.6:
		at = n.rig.global_position
	var run: bool = n.rig.get_speed() > 2.6
	# An ordinary walk has a force of 0.38. Crouched steps come with much less.
	var db := clampf(linear_to_db(force / (0.8 if run else 0.38)), -14.0, 2.0)
	_step(n, "run" if run else "walk", at, db, force * 0.8)
	# A guard or an enemy at your back. Residents, whom the server does not know, are only the crowd.
	if n.id >= 0 and n.id != _me and _carry(n) > SILENT:
		director.steps_behind(at, SoundBank.shared().items["step/concrete_walk"]["gain"] + db + _carry(n))
	if randf() < (0.6 if run else 0.3):
		_play(n, "foot/cloth", _hips(n), db - 4.0)


func _step(n: Near, gait: String, at: Vector3, db: float, dust: float) -> void:
	var floor_is := surface(n, at)
	_play(n, "step/%s_%s" % [floor_is, gait], at, db)
	if floor_is == "dust" and VfxRoot.current:
		var planet: int = _world().surroundings["planet"]
		VfxRoot.current.steps.step(at, World.LOOKS[planet]["sand"], dust, n.rig.global_basis.y)


## What someone stands on: deck, grate, concrete, tile, dust, stone or wood.
func surface(n: Near, at: Vector3) -> String:
	if n.ship >= 0:
		var model: ShipModel = director.stage.ships.get(n.ship)
		return deck(model.data, model.to_local(at)) if model else "deck"
	for place: Place in director.stage.places.values():
		var here := floor_at(place.place, place.to_local(at))
		if here != "":
			return here
	var world := _world()
	if world and world.surroundings.get("has_ground", false) and _on_ground(world, at):
		var up := n.rig.basis.y
		var under: Dictionary = director._game.call("floor_under", n.rig.position + up * 0.5, up * -1.5, n.id) if n.id >= 0 else {}
		# The ground is drawn as bare rock where it is steeper than this.
		return "stone" if under.has("normal") and up.dot(under["normal"]) < 0.86 else "dust"
	return "concrete"


static func deck(ship: ShipData, at: Vector3) -> String:
	var floors: Dictionary = DECKS.get(ship.name, {})
	var room := ship.room_at(at, 0.15) if not floors.is_empty() else ""
	return "grate" if ship.name == "slow_lorry" and room.begins_with("corridor") else floors.get(room, floors.get("", "deck"))


## "" where nothing special is known.
static func floor_at(place: String, at: Vector3) -> String:
	for f: Array in FLOORS.get(place, []):
		if f[0].has_point(at):
			return f[1]
	return ""


## True on the moon itself, false on anything built there.
func _on_ground(world: World, at: Vector3) -> bool:
	var ground := world.get_node("Ground")
	var planet: int = world.surroundings["planet"]
	var t: Array = director._game.call("true_place", at)
	var p: Array = ground.call("convert", t[0], t[1], t[2], t[3], planet, t[4])
	var high: float = sqrt(p[0] * p[0] + p[1] * p[1] + p[2] * p[2]) - world.surroundings["planet_radius"]
	return absf(high - ground.call("ground_height", planet, p[0], p[1], p[2])) < 0.3


func _world() -> World:
	return director.stage.get_parent().get("world")


## Everything about a person that is not a step on the level.
func _follow(n: Near, dt: float) -> void:
	n.age += dt
	n.quiet -= dt
	n.ship = int(director._game.call("ship_of", n.id)) if n.id >= 0 else -1
	var up := n.rig.basis.y
	var moved := n.rig.position - n.at
	n.at = n.rig.position
	var was := n.vel
	n.vel = moved / dt if moved.length() < 1.0 and dt > 0.0 else Vector3.ZERO # a longer jump is a change of floor
	var rise := n.vel.dot(up)
	var before := n.stance
	n.stance = n.rig.get_stance()
	if n.stance != before and n.age > 0.3:
		_change(n, before, rise)
	n.drop = maxf(-rise, n.drop * exp(-dt * 6.0))
	match n.stance:
		CLIMB:
			# On a ladder each foot in turn takes the next rung. Faster than this is pulling up over an edge.
			if absf(rise) < 1.1:
				n.climbed += absf(rise) * dt
			if n.climbed > RUNG:
				n.climbed -= RUNG
				_play(n, "foot/ladder", n.rig.global_position, -3.0)
		SWIM:
			# The same time a drawn stroke takes.
			n.stroke += dt * minf(0.5 + 0.35 * n.vel.length(), 1.15)
			if n.stroke > 1.0:
				n.stroke -= 1.0
				_play(n, "swim/stroke", _hips(n), lerpf(-14.0, 0.0, smoothstep(0.1, 0.9, n.vel.length())))
		FLOAT:
			# Being stopped is drawn over a few frames. The jets would take far longer.
			n.went = n.went.lerp(n.vel, minf(dt * 7.0, 1.0))
			var lost := (n.went - n.vel).length()
			if n.quiet <= 0.0 and n.age > SETTLE and lost > 0.7:
				n.quiet = 0.5
				n.went = n.vel
				_play(n, "foot/grab", _hips(n), lerpf(-10.0, 0.0, clampf(lost / 3.0, 0.0, 1.0)))
			# A steady push in mid air can only be the jets.
			n.pushed = lerpf(n.pushed, (n.vel - was).length() / dt if dt > 0.0 else 0.0, minf(dt * 4.0, 1.0))
			n.puffed -= dt
			if n.quiet <= 0.0 and n.puffed <= 0.0 and n.age > SETTLE and n.pushed > JETS:
				n.puffed = 0.4
				_play(n, "suit/jet", _hips(n))
				if VfxRoot.current:
					# Cold gas from the pack, away from where it pushes.
					var pack := _hips(n) + n.rig.global_basis.z * 0.3
					VfxRoot.current.steps.step(pack, Color(0.85, 0.88, 0.92), 0.25, was - n.vel)
	var down: bool = n.rig.is_down()
	if down != n.down:
		n.down = down
		n.quiet = 0.6
		_play(n, "foot/fall" if down else "foot/cloth", n.rig.global_position)
	if _bodies.has(n.id):
		_wear(n, _bodies[n.id], dt)


func _change(n: Near, before: int, rise: float) -> void:
	var feet := n.rig.global_position
	match n.stance:
		FALL when before in [STAND, CROUCH] and rise > 1.0:
			_step(n, "run", feet, -7.0, 0.3)
			_play(n, "foot/cloth", _hips(n))
		STAND, CROUCH when before == FALL and n.drop > 1.2:
			n.quiet = 0.3
			_step(n, "land", feet, clampf(remap(n.drop, 1.5, 6.0, -5.0, 1.0), -6.0, 3.0), clampf(n.drop / 5.0, 0.3, 1.0))
			_play(n, "foot/cloth", _hips(n))
			if n.drop > 8.0:
				_play(n, "foot/fall", feet)
		STAND, CROUCH when before == FLOAT:
			n.quiet = 0.3
			_play(n, "foot/mag", feet)
		CLIMB:
			n.climbed = 0.0
			_play(n, "foot/grab", _hips(n), -3.0)
		SWIM:
			n.stroke = 0.0
			_play(n, "swim/splash", feet, clampf(remap(n.drop, 0.0, 6.0, -14.0, 0.0), -14.0, 0.0))
		FLOAT:
			n.quiet = 0.5
			n.went = n.vel


## Helmet and hand tool, from what the server says.
func _wear(n: Near, body: Dictionary, dt: float) -> void:
	var fresh := n.helmet == null
	if n.helmet != body["helmet_on"]:
		n.helmet = body["helmet_on"]
		if not fresh:
			_play(n, "foot/helmet_on" if n.helmet else "foot/helmet_off", n.rig.eye_transform().origin)
	var holding: bool = body.get("holding", false)
	if holding != n.holding:
		n.holding = holding
		var heard := fresh or n.quiet > 0.0
		n.quiet = 0.5
		if not heard:
			_play(n, "foot/grab" if holding else "foot/cloth", _hips(n), -3.0)
	var tool: Variant = body.get("tool")
	if tool != n.tool:
		if not fresh:
			_play(n, "tool/away" if tool == null else "tool/out" if n.tool == null else "use/switch", n.rig.tool_mount().global_position)
		n.tool = tool
	var id := "tool/" + str(tool).to_lower() if tool in HEADS else ""
	var on: bool = body.get("tool_on", false) and id != ""
	if on and n.loop_id != id and SoundBank.shared().has(id):
		_stop_loop(n)
		n.loop = LoopLayer.new(n.rig.tool_mount(), id, true, 0.08, 0.15)
		n.loop_id = id
	if n.loop:
		n.loop.to(db_to_linear(_carry(n)) if on and n.loop_id == id else 0.0, dt)


func _stop_loop(n: Near) -> void:
	if n.loop:
		n.loop.player.queue_free()
	n.loop = null
	n.loop_id = ""


func _play(n: Near, id: String, at: Vector3, db := 0.0) -> void:
	var carry := _carry(n)
	if carry > SILENT and SoundBank.shared().has(id):
		director.play_at(id, at, db + carry, 0.04, n.id == _me)


## How well their noise reaches the player, decibels. Nothing passes a hull, or space.
func _carry(n: Near) -> float:
	if n.id == _me:
		return OWN
	if n.ship != director.aboard:
		return SILENT
	var air := AudioMix.air_gain(director.air_here)
	return AudioMix.to_db(air) if air > 0.01 else SILENT


func _hips(n: Near) -> Vector3:
	if n.id < 0:
		return n.rig.global_position + n.rig.global_basis.y
	# Seated, the drawn body is not kept up to date.
	var at: Transform3D = director._game.call("transform_of", n.id)
	return at.origin + at.basis.y


## How hard the player works. It builds up over a few seconds and takes longer to pass.
func _breathe(mine: Near, me: Dictionary, dt: float) -> void:
	var want := 0.0
	if mine:
		var speed := mine.vel.length()
		match mine.stance:
			STAND, CROUCH: want = 0.8 * smoothstep(1.0, 5.5, speed)
			FALL: want = 0.5 if mine.drop > 5.0 else effort
			CLIMB: want = 0.7
			SWIM: want = 0.3 + 0.4 * smoothstep(0.2, 1.2, speed)
		if mine.stance != SEATED and me["person"] is Dictionary and me["person"].get("carrying") != null:
			want += 0.15
	var own: Dictionary = me["own_person"] if me.get("own_person") is Dictionary else {}
	if not own.is_empty():
		var hurt: float = 1.0 - minf(own["limbs"][0], own["limbs"][1])
		want = maxf(want, maxf(hurt * 0.6, smoothstep(0.2, 0.0, own["air"])))
	effort = lerpf(effort, minf(want, 1.0), 1.0 - exp(-dt / (4.0 if want > effort else 9.0)))
	director.set_effort(effort)
	if VfxRoot.current:
		# Colder suits fog more. Seen from behind there is no visor to fog.
		var seen: bool = director.helmet and director.aboard < 0 and not director.stage.get_parent().get("outside")
		VfxRoot.current.steps.breathe(dt, seen, effort, clampf((300.0 - own.get("temperature", 294.0)) / 30.0, 0.0, 1.0))
