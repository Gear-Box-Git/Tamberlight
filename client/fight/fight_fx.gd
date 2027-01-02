class_name FightFx
extends Node3D
## Flashes, tracers, dust, blasts, smoke and the sounds of a fight. What happens aboard a ship hangs from her, or
## she would fly out from under it. The rest moves along when the drawing origin does.

const COLOURS := {"Bullet": Color("ffd9a0"), "Blast": Color("ffb060"), "Beam": Color("8fe8ff"), "Rail": Color("b7c8ff"), "CuttingHeat": Color("ffa040")}
const HOLES := 48
const HOLES_SEEN := 40.0 ## metres
const STREAK := 9.0
const CASES := 60
## Radius and length of a spent case, metres, and its colour, by the kind of gun. The others throw none.
const CASE := {"Pistol": [0.0052, 0.019], "ShortGun": [0.0052, 0.021], "Shotgun": [0.0098, 0.062], "Rifle": [0.0055, 0.043], "LongGun": [0.0075, 0.066], "SupportGun": [0.006, 0.05]}
## Seconds after the shot that a gun worked by hand lets go of its case.
const BY_HAND_S := 0.28
const FLARE_FOR := 20.0
## A shot is heard whole up to the first of these distances, and from the second only as a far one, metres.
const FAR := Vector2(30.0, 110.0)
## A thrown thing that changes its speed by this much at once has bounced, m/s.
const BOUNCED := 1.8
const BOUNCE_APART := 0.14 ## seconds
## A bullet that goes by this near is heard to, metres, and no more often than this, seconds.
const GOES_BY := 2.5
const PASS_APART := 0.07

var _entities: Node3D
var _people: FightPeople
var _tracers: Array = [] # {"node", "on", "from", "to", "at", "speed", "then": Callable}, from and to as `on` has them
var _holes: Array = [] # decals, some gone with their ship
var _tossed: Dictionary[int, Node3D] = {}
var _speeds: Dictionary[int, Vector3] = {} # of those things
var _knocked: Dictionary[int, float] = {} # seconds since they last did
var _brief: Array = [] # [node, seconds left, seconds in all, light or null, energy]
var _flares: Array = [] # [node, up, age]
var _soft: Array[Dictionary] = [] # softened flashes: {"node", "on", "glow", "peak"}
var _streak_mesh: BoxMesh
var _fire_mesh: SphereMesh
var _glows: Dictionary[Color, StandardMaterial3D] = {}
var _hole: Texture2D
var _aboard: FootVfx # dust in a ship's rooms
var _origin: Array = []
var _passed := 0.0
var _cases: Array = [] # {"node", "on", "vel", "spin", "up", "floor", "knocks"}, as `on` has them, and only the node once it lies still
var _case_meshes: Dictionary[String, Mesh] = {}


func _init(entities: Node3D, people: FightPeople) -> void:
	_entities = entities
	_people = people


func _ready() -> void:
	_streak_mesh = BoxMesh.new()
	_streak_mesh.size = Vector3(0.012, 0.012, 1)
	_fire_mesh = SphereMesh.new()
	_fire_mesh.radius = 0.035
	_fire_mesh.height = 0.22
	_fire_mesh.radial_segments = 8
	_fire_mesh.rings = 4
	Game.origin_moved.connect(_moved)


func clear() -> void:
	for t: Dictionary in _tracers:
		_drop(t["node"])
	_tracers.clear()
	for b: Array in _brief:
		_drop(b[0])
	_brief.clear()
	for s: Dictionary in _soft:
		_drop(s["node"])
	_soft.clear()
	for f: Array in _flares:
		_drop(f[0])
	_flares.clear()
	for h: Variant in _holes:
		_drop(h)
	_holes.clear()
	for c: Dictionary in _cases:
		_drop(c["node"])
	_cases.clear()
	_origin = []


static func _drop(node: Variant) -> void:
	if is_instance_valid(node):
		node.queue_free()


## The game draws from another place now. What hangs from a ship is moved with her.
func _moved() -> void:
	var was := _origin
	_origin = Game.true_place(Vector3.ZERO)
	if was.is_empty() or was[0] != _origin[0]:
		clear()
		_origin = Game.true_place(Vector3.ZERO)
		return
	var by := Vector3(was[1] - _origin[1], was[2] - _origin[2], was[3] - _origin[3])
	for n: Node3D in get_children():
		n.position += by
	for t: Dictionary in _tracers:
		if t["on"] == self:
			t["from"] += by
			t["to"] += by
	for c: Dictionary in _cases:
		if is_instance_valid(c["node"]) and c["on"] == self:
			c["floor"] += by.dot(c["up"])
	_speeds.clear()


## What something of this ship's hangs from.
func _on(ship: int) -> Node3D:
	return _entities.nodes[ship] if ship >= 0 and _entities.nodes.has(ship) else self


func _process(dt: float) -> void:
	_passed += dt
	_fly(dt)
	_drop_cases(dt)
	_toss(dt)
	_swell(dt)
	for i in range(_brief.size() - 1, -1, -1):
		var b: Array = _brief[i]
		b[1] -= dt
		if not is_instance_valid(b[0]):
			_brief.remove_at(i) # its ship has gone
			continue
		if b[3] != null:
			b[3].light_energy = b[4] * maxf(0.0, b[1] / b[2])
		if b[1] <= 0.0:
			b[0].queue_free()
			_brief.remove_at(i)
	for i in range(_flares.size() - 1, -1, -1):
		var f: Array = _flares[i]
		f[2] += dt
		var node: Node3D = f[0]
		# Up fast, then hanging and drifting down.
		node.global_position += f[1] * (22.0 * exp(-f[2] * 0.9) - 0.6) * dt
		# Softened it takes light slowly and burns without a flicker, no dimmer: it is there to see by.
		(node.get_child(0) as OmniLight3D).light_energy = 9.0 * clampf(FLARE_FOR - f[2], 0, 1) * (0.92 * minf(f[2], 1.0) if Soften.on() else randf_range(0.85, 1.0))
		if f[2] > FLARE_FOR:
			node.queue_free()
			_flares.remove_at(i)


# Guns


## The flash and the noise of a gun going off.
func fire(who: int, spec: Dictionary) -> void:
	if spec.is_empty():
		return
	var at := _people.muzzle(who)
	var energy: String = spec["energy"]
	var quiet := 20.0 * log(clampf(spec["noise"] / 200.0, 0.1, 2.0)) / log(10.0)
	# Far off, the crack is lost and the echo is all there is.
	var ears := get_viewport().get_camera_3d()
	var far := smoothstep(FAR.x, FAR.y, ears.global_position.distance_to(at)) if ears != null else 0.0
	if far < 1.0:
		_sound(GunVoice.shot(spec), at, quiet + linear_to_db(sqrt(1.0 - far)), who)
	if far > 0.0:
		_sound("gun/far", at, quiet + linear_to_db(sqrt(far)), who)
	var worked := GunVoice.worked(spec)
	if worked != "":
		get_tree().create_timer(spec["gap"] * GunVoice.WORKED_AT).timeout.connect(_work.bind(worked, who))
	var gun := _people.gun_of(who)
	if gun != null:
		gun.show_event(&"Shot", 0, spec["gap"])
		if energy == "Bullet" and spec["feed"] != "Break":
			_throw_case(who, gun, spec)
	if spec["flash"] > 0.05:
		_flash(_on(Game.ship_of(who)), at, COLOURS[energy], 2.2 * spec["flash"], 0.05)
		if gun != null and gun.is_visible_in_tree():
			_fire(gun.point("muzzle"), COLOURS[energy], spec["flash"])
			_puff(Game.ship_of(who), at - gun.global_basis.z * 0.12, Color(0.62, 0.61, 0.60), 0.12 + 0.18 * minf(1.0, spec["flash"]), -gun.global_basis.z)


## The case of a round just fired leaves to the right and a little back, and comes to rest at the shooter's feet.
func _throw_case(who: int, gun: GunModel, spec: Dictionary) -> void:
	if not CASE.has(spec["kind"]) or not gun.is_visible_in_tree():
		return
	if GunModel.BY_HAND.has(gun.id):
		await get_tree().create_timer(BY_HAND_S).timeout
		if not is_instance_valid(gun):
			return
	var on := _on(Game.ship_of(who))
	var stands := Game.transform_of(who)
	var node := MeshInstance3D.new()
	node.mesh = _case_mesh(spec["kind"])
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	node.visibility_range_end = 15.0
	on.add_child(node)
	var port := gun.point("bolt")
	var b := gun.global_basis.orthonormalized()
	node.global_transform = Transform3D(b, (port.global_position if port != null else gun.global_position - b.z * 0.05) + b.x * 0.025 + b.y * 0.015)
	var vel := b.x * randf_range(2.0, 2.8) + b.y * randf_range(0.7, 1.3) + b.z * randf_range(0.1, 0.7)
	var inward := on.global_basis.inverse()
	var up := (inward * stands.basis.y).normalized()
	_cases.append({"node": node, "on": on, "vel": inward * vel, "spin": Vector3(randf_range(-25, 25), randf_range(-14, 14), randf_range(-25, 25)), "up": up,
		"floor": on.to_local(stands.origin).dot(up) + CASE[spec["kind"]][0], "knocks": 0})
	if _cases.size() > CASES:
		_drop(_cases.pop_front()["node"])


func _drop_cases(dt: float) -> void:
	for i in range(_cases.size() - 1, -1, -1):
		var c: Dictionary = _cases[i]
		if not is_instance_valid(c["node"]):
			_cases.remove_at(i)
			continue
		if c["knocks"] > 3:
			continue
		var node: MeshInstance3D = c["node"]
		var up: Vector3 = c["up"]
		c["vel"] -= up * 9.8 * dt
		node.position += c["vel"] * dt
		node.basis = Basis.from_euler(c["spin"] * dt) * node.basis
		var low: float = node.position.dot(up) - c["floor"]
		if low > 0.0:
			continue
		node.position -= up * low
		if c["knocks"] == 0:
			_sound("gun/case", node.global_position)
		c["knocks"] += 1
		var down: Vector3 = up * c["vel"].dot(up)
		c["vel"] = (c["vel"] - down) * 0.55 - down * 0.32
		c["spin"] *= 0.6
		if c["knocks"] > 3: # it lies on its side
			var along := node.basis.z.slide(up)
			along = along.normalized() if along.length() > 0.01 else up.cross(Vector3.RIGHT).normalized()
			node.basis = Basis(up.cross(along), up, along)


## A brass tube along z, red with a brass head for a shotgun.
func _case_mesh(kind: String) -> Mesh:
	if not _case_meshes.has(kind):
		var size_of: Array = CASE[kind]
		var s := SurfaceTool.new()
		s.begin(Mesh.PRIMITIVE_TRIANGLES)
		var tube := CylinderMesh.new()
		tube.top_radius = size_of[0] * (0.8 if kind in ["Rifle", "LongGun", "SupportGun"] else 1.0)
		tube.bottom_radius = size_of[0]
		tube.height = size_of[1]
		tube.radial_segments = 10
		tube.rings = 1
		s.append_from(tube, 0, Transform3D(Basis(Vector3.RIGHT, -PI / 2), Vector3.ZERO))
		var mesh := s.commit()
		var look := StandardMaterial3D.new()
		look.albedo_color = Color("8f2a1e") if kind == "Shotgun" else Color("b98a3e")
		look.metallic = 0.1 if kind == "Shotgun" else 0.9
		look.roughness = 0.45 if kind == "Shotgun" else 0.3
		mesh.surface_set_material(0, look)
		_case_meshes[kind] = mesh
	return _case_meshes[kind]


## Where each of its shots went. `paths` comes from the game: {"from", "to", "normal" if it hit}.
func paths(who: int, all: Array, spec: Dictionary) -> void:
	var ship: int = Game.ship_of(who)
	var on := _on(ship)
	var from := on.to_local(_people.muzzle(who))
	var energy: String = spec.get("energy", "Bullet")
	for i in all.size():
		var p: Dictionary = all[i]
		if p["to"] == null:
			continue
		var to := on.to_local(p["to"])
		var normal: Vector3 = on.global_basis.inverse() * p["normal"] if p.has("normal") else Vector3.ZERO
		var land := func() -> void:
			if normal != Vector3.ZERO:
				_impact(on.to_global(to), on.global_basis * normal, energy, ship, i == 0)
		var speed: float = spec.get("speed", 0.0)
		_goes_by(who, on.to_global(from), p["to"], energy)
		if speed <= 0.0:
			_beam(on, from, to, COLOURS[energy])
			land.call()
		else:
			_tracers.append({"node": _streak(on, COLOURS[energy]), "on": on, "from": from, "to": to, "at": 0.0, "speed": speed, "then": land})


## The snap of a shot that just misses the player.
func _goes_by(who: int, from: Vector3, to: Vector3, energy: String) -> void:
	var ears := get_viewport().get_camera_3d()
	if ears == null or who == _people.me or energy == "Blast" or _passed < PASS_APART:
		return
	var at := Geometry3D.get_closest_point_to_segment(ears.global_position, from, to)
	if at.distance_to(ears.global_position) < GOES_BY and at.distance_to(from) > 4.0 and at.distance_to(to) > 0.3:
		_passed = 0.0
		_sound("gun/pass", at)


## The player's own shot found someone: heard at the ear, however far away they are.
func found(plate: bool, fell: bool) -> void:
	_sound("hit/mark_plate" if plate else "hit/mark", _people.muzzle(_people.me), 0.0, _people.me)
	if fell:
		_sound("hit/mark_fell", _people.muzzle(_people.me), 0.0, _people.me)


func gun_sound(who: int, event: String) -> void:
	var id := GunVoice.moment(event, _people.spec_of(who))
	if id != "":
		_sound(id, _people.muzzle(who), 0.0, who)


## The pump, lever or bolt after a shot, if the gun is still in hand.
func _work(id: String, who: int) -> void:
	if GunVoice.worked(_people.spec_of(who)) == id:
		_sound(id, _people.muzzle(who), 0.0, who)


func swung(who: int) -> void:
	_sound("melee/swing", _people.muzzle(who), 0.0, who)


## A blow or a shot landed on someone.
func struck(who: int, limb: String, plate: bool) -> void:
	var up: float = {"Head": 1.65, "Chest": 1.25, "LeftArm": 1.2, "RightArm": 1.2, "LeftLeg": 0.6, "RightLeg": 0.6}.get(limb, 1.2)
	var side: float = {"LeftArm": -0.25, "RightArm": 0.25, "LeftLeg": -0.1, "RightLeg": 0.1}.get(limb, 0.0)
	var t := Game.transform_of(who)
	if _people.how(who) in ["Down", "Pressing", "Still"]:
		up = 0.2
	var at := t * Vector3(side, up, 0)
	var ship: int = Game.ship_of(who)
	_sound("hit/plate" if plate else "hit/body", at, 0.0, who)
	if plate:
		_flash(_on(ship), at, Color("ffe0b0"), 0.8, 0.06)
	else:
		_puff(ship, at, Color(0.30, 0.05, 0.04), 0.55, t.basis.y)


## Dust where someone goes down on open ground. PersonSound has the noise of it. We are told of those who already
## lay there when they came into sight, too: they are not drawn yet.
func fell(who: int) -> void:
	var t := Game.transform_of(who)
	var hearing := FightSound.current
	if _people._all[who].rig != null and hearing != null and hearing.surface(t.origin, t.basis.y, Game.ship_of(who)) == "dirt":
		_puff(-1, t.origin, VfxRoot.current.ground_colour() if VfxRoot.current else Color(0.55, 0.45, 0.35), 1.0, t.basis.y)


func _fly(dt: float) -> void:
	for i in range(_tracers.size() - 1, -1, -1):
		var t: Dictionary = _tracers[i]
		if not is_instance_valid(t["on"]):
			_tracers.remove_at(i) # its ship has gone
			continue
		var way: Vector3 = t["to"] - t["from"]
		var far := way.length()
		t["at"] += t["speed"] * dt
		var node: MeshInstance3D = t["node"]
		if t["at"] >= far or far < 0.05:
			t["then"].call()
			node.queue_free()
			_tracers.remove_at(i)
			continue
		var dir := way / far
		var long := minf(STREAK, minf(t["at"], far))
		_lay(node, t["from"] + dir * (t["at"] - long), t["from"] + dir * t["at"])


func _streak(on: Node3D, colour: Color) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	node.mesh = _streak_mesh
	node.material_override = _glow(colour * 3.0)
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	node.visible = false
	on.add_child(node)
	return node


func _beam(on: Node3D, from: Vector3, to: Vector3, colour: Color) -> void:
	if Soften.on():
		# One that goes where the last went keeps that one lit.
		for s: Dictionary in _soft:
			if is_instance_valid(s["node"]) and s["on"] == on and s.has("from") and s["from"].distance_to(from) < 0.5 and s["to"].distance_to(to) < 1.0:
				_lay(s["node"], from, to)
				s["glow"].feed()
				return
		var line := _streak(on, colour)
		_lay(line, from, to)
		_add_soft(line, on, colour * 3.0).merge({"from": from, "to": to})
		return
	var node := _streak(on, colour)
	_lay(node, from, to)
	_brief.append([node, 0.07, 0.07, null, 0.0])


func _lay(node: MeshInstance3D, from: Vector3, to: Vector3) -> void:
	var way := to - from
	if way.length() < 0.02:
		return
	node.visible = true
	var up := Vector3.UP if absf(way.normalized().y) < 0.99 else Vector3.RIGHT
	node.transform = Transform3D(Basis.looking_at(way, up).scaled_local(Vector3(1, 1, way.length())), (from + to) * 0.5)


## `ship` is the one it was fired in, or -1.
func _impact(at: Vector3, normal: Vector3, energy: String, ship: int, loud: bool) -> void:
	var hearing := FightSound.current
	# From outside a hull is hit a little beyond the rooms in it.
	if ship < 0 and hearing != null:
		ship = hearing.ship_at(at, 1.5)
	var what := hearing.surface(at, normal, ship) if hearing != null else "wall"
	match what:
		"dirt": _puff(ship, at + normal * 0.03, VfxRoot.current.ground_colour() if VfxRoot.current else Color(0.55, 0.45, 0.35), 0.8, normal)
		"wall": _puff(ship, at + normal * 0.03, Color(0.55, 0.50, 0.45), 0.5, normal)
		"metal": _puff(ship, at + normal * 0.03, Color(0.35, 0.35, 0.36), 0.2, normal)
	_flash(_on(ship), at + normal * 0.05, COLOURS[energy], 1.1 if what == "metal" else 0.5, 0.05)
	if loud:
		_sound("hit/" + what, at)
	if energy == "Blast":
		return
	var d := Decal.new()
	d.cull_mask = VfxKit.SOLID
	d.texture_albedo = _hole_texture()
	d.size = Vector3(0.09, 0.12, 0.09)
	d.upper_fade = 0.1
	d.lower_fade = 0.1
	d.distance_fade_enabled = true
	d.distance_fade_begin = HOLES_SEEN * 0.7
	d.distance_fade_length = HOLES_SEEN * 0.3
	# In a ship or on her hull the hole goes along with her.
	_on(ship).add_child(d)
	var side := normal.cross(Vector3.UP if absf(normal.y) < 0.9 else Vector3.RIGHT).normalized()
	d.global_transform = Transform3D(Basis(side, normal, side.cross(normal)), at)
	_holes.append(d)
	if _holes.size() > HOLES:
		_drop(_holes.pop_front())


## Fire at the end of the barrel, for a moment.
func _fire(muzzle: Node3D, colour: Color, size: float) -> void:
	if Soften.on():
		for s: Dictionary in _soft:
			if is_instance_valid(s["node"]) and s["on"] == muzzle:
				s["glow"].feed()
				return
	var m := MeshInstance3D.new()
	m.mesh = _fire_mesh
	m.material_override = _glow(colour * 5.0)
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	muzzle.add_child(m)
	m.transform = Transform3D(Basis(Vector3.RIGHT, PI / 2).scaled(Vector3.ONE * clampf(size, 0.3, 1.6) * randf_range(0.8, 1.2)), Vector3(0, 0, -0.09))
	if Soften.on():
		_add_soft(m, muzzle, colour * 5.0)
		return
	_brief.append([m, 0.035, 0.035, null, 0.0])


# Thrown things


func thrown(e: Dictionary) -> void:
	if e.get("place") == null:
		return
	if e["kind"] != "flare":
		_sound("melee/throw", e["place"])
		return
	var node := Node3D.new()
	var lamp := OmniLight3D.new()
	lamp.light_color = Color("ff5a3c")
	lamp.omni_range = 60.0
	node.add_child(lamp)
	var ball := MeshInstance3D.new()
	var shape := SphereMesh.new()
	shape.radius = 0.12
	shape.height = 0.24
	ball.mesh = shape
	ball.material_override = _glow(Color("ff6a48") * 12.0)
	if Soften.on():
		ball.material_override = _glow(Color("ff6a48") * 3.0)
	node.add_child(ball)
	add_child(node)
	node.global_position = e["place"]
	var camera := get_viewport().get_camera_3d()
	_flares.append([node, camera.global_basis.y if camera != null else Vector3.UP, 0.0])
	_sound("melee/flare", e["place"])


func _toss(dt: float) -> void:
	var now := {}
	for t: Dictionary in Game.thrown():
		if t["place"] == null or t["kind"] in ["flare", "call"]: # a flare is drawn by `thrown`, a call is a marker
			continue
		now[t["id"]] = true
		if not _tossed.has(t["id"]):
			var made := (load("res://assets/gear/thrown/%s.glb" % t["kind"]) as PackedScene).instantiate() as Node3D
			GearLook.dress(made)
			add_child(made)
			_tossed[t["id"]] = made
			made.global_position = t["place"]
		var node := _tossed[t["id"]]
		var moved: float = node.global_position.distance_to(t["place"])
		_knock(t["id"], t["kind"], node.global_position, t["place"], dt)
		node.global_position = t["place"]
		if moved > 0.005:
			node.rotate_object_local(Vector3.RIGHT, minf(moved * 3.0, dt * 14.0))
	for id: int in _tossed.keys():
		if not now.has(id):
			_tossed[id].queue_free()
			_tossed.erase(id)
			_speeds.erase(id)
			_knocked.erase(id)


## A thrown thing that turns or stops at once has met something hard.
func _knock(id: int, kind: String, was: Vector3, at: Vector3, dt: float) -> void:
	_knocked[id] = _knocked.get(id, 1.0) + dt
	if dt <= 0.0 or was == at:
		return
	var speed := (at - was) / dt
	var before: Vector3 = _speeds.get(id, speed)
	# Drawn steps are uneven, so the speed it is compared with follows behind.
	var change := (speed - before).length()
	_speeds[id] = speed if change > BOUNCED else before.lerp(speed, 0.4)
	if change > BOUNCED and change < 60.0 and _knocked[id] > BOUNCE_APART:
		_knocked[id] = 0.0
		_sound("throw/stick" if kind.ends_with("foam") else "throw/bounce", at, lerpf(-12.0, 0.0, clampf(change / 14.0, 0.0, 1.0)))


func went(e: Dictionary) -> void:
	var at: Variant = e.get("place")
	if at == null:
		return
	var kind: String = e["kind"]
	var ship := FightSound.current.ship_at(at) if FightSound.current != null else -1
	var on := _on(ship)
	var up: Vector3 = on.global_basis.y if ship >= 0 else VfxRoot.current.up_at(at) if VfxRoot.current != null else Vector3.UP
	var stand := ShipVfx._level(up)
	if kind.ends_with("frag") or kind == "shell":
		_sound("blast/frag", at, 1.0)
		_flash(on, at, Color("ffc070"), 14.0, 0.22, 26.0)
		for i in 5:
			_puff(ship, at + stand * Vector3(randf_range(-0.8, 0.8), randf_range(0.0, 0.9), randf_range(-0.8, 0.8)), Color(0.22, 0.20, 0.18), 1.0, up)
	elif kind.ends_with("flash"):
		_sound("blast/flash", at)
		_flash(on, at, Color.WHITE, 40.0, 0.3, 40.0)
	elif kind.ends_with("pulse"):
		_sound("blast/pulse", at)
		_flash(on, at, Color("7fb8ff"), 10.0, 0.4, 14.0)
	elif kind.ends_with("smoke"):
		_sound("blast/smoke", at)
		_cloud(on, Transform3D(stand, at + up * 0.8))
	elif kind.ends_with("foam"):
		_sound("blast/foam", at)
		for i in 6:
			_puff(ship, at + stand * Vector3(randf_range(-0.5, 0.5), randf_range(0.0, 0.7), randf_range(-0.5, 0.5)), StuckThing.FOAM, 0.8, up)
	elif kind.ends_with("light"):
		_sound("throw/stick", at)


## Smoke that hides what is in it. The server gives it 25 seconds and the same size.
func _cloud(on: Node3D, at: Transform3D) -> void:
	var p := ParticleProcessMaterial.new()
	p.direction = Vector3.UP
	p.spread = 80.0
	p.initial_velocity_min = 0.4
	p.initial_velocity_max = 1.8
	p.damping_min = 0.35
	p.damping_max = 0.7
	p.gravity = Vector3(0, 0.05, 0)
	p.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = 1.2
	p.angle_max = 360.0
	p.anim_offset_max = 1.0
	p.scale_min = 1.6
	p.scale_max = 2.6
	p.scale_curve = PlaceVfx._grow(0.25)
	var g := VfxKit.particles(70, 9.0, p, PlaceVfx._puff(Color(0.62, 0.62, 0.60), 0.85, 1.0, 0.08), VfxKit.quad(), AABB(Vector3(-9, -3, -9), Vector3(18, 12, 18)))
	g.explosiveness = 0.2
	on.add_child(g)
	g.global_transform = at
	get_tree().create_timer(16.0).timeout.connect(func() -> void:
		if is_instance_valid(g):
			g.emitting = false)
	_brief.append([g, 26.0, 26.0, null, 0.0])


# Small parts


func _flash(on: Node3D, at: Vector3, colour: Color, energy: float, seconds: float, reach := 9.0) -> void:
	if Soften.on():
		# A flash near one that still glows is that one again, moved there.
		for s: Dictionary in _soft:
			if is_instance_valid(s["node"]) and s["node"] is OmniLight3D and s["on"] == on and s["node"].light_color == colour and s["node"].global_position.distance_to(at) < 2.5:
				s["node"].global_position = at
				s["peak"] = maxf(s["peak"], energy * Soften.DIM)
				s["glow"].feed()
				return
	var l := OmniLight3D.new()
	l.light_color = colour
	l.light_energy = energy
	l.omni_range = reach
	# A blast would light the rooms next door.
	if reach > 20.0:
		l.shadow_enabled = true
		l.omni_shadow_mode = OmniLight3D.SHADOW_DUAL_PARABOLOID
	on.add_child(l)
	l.global_position = at
	if Soften.on():
		l.light_energy = 0.0
		var s := {"node": l, "on": on, "glow": Soften.Glow.new(), "peak": energy * Soften.DIM}
		s["glow"].fall = maxf(Soften.FALL, seconds * 2.0)
		s["glow"].feed()
		_soft.append(s)
		return
	_brief.append([l, seconds, seconds, l, energy])


## A glowing shape that swells and fades, dimmer than `colour`.
func _add_soft(node: MeshInstance3D, on: Node3D, colour: Color) -> Dictionary:
	var m := _glow(colour).duplicate() as StandardMaterial3D
	m.albedo_color = Color.BLACK # it adds to what is behind, so black is nothing
	node.material_override = m
	var s := {"node": node, "on": on, "glow": Soften.Glow.new(), "peak": Soften.DIM, "colour": colour}
	s["glow"].feed()
	_soft.append(s)
	return s


func _swell(dt: float) -> void:
	for i in range(_soft.size() - 1, -1, -1):
		var s := _soft[i]
		if not is_instance_valid(s["node"]):
			_soft.remove_at(i)
			continue
		var glow: Soften.Glow = s["glow"]
		var level: float = glow.step(dt) * s["peak"]
		if s["node"] is OmniLight3D:
			s["node"].light_energy = level
		else:
			var c: Color = s["colour"] * level
			(s["node"].material_override as StandardMaterial3D).albedo_color = Color(c.r, c.g, c.b)
		if glow.done():
			s["node"].queue_free()
			_soft.remove_at(i)


## Dust off a surface, away from it. In a ship it has to fly along with her.
func _puff(ship: int, at: Vector3, colour: Color, strength: float, up: Vector3) -> void:
	if VfxRoot.current == null:
		return
	if ship < 0 or _on(ship) == self:
		VfxRoot.current.steps.step(at, colour, strength, up)
		return
	if not is_instance_valid(_aboard):
		_aboard = FootVfx.new()
		_on(ship).add_child(_aboard)
		for g in _aboard._puffs:
			g.top_level = false
	elif _aboard.get_parent() != _on(ship):
		_aboard.reparent(_on(ship), false)
	_aboard.step(at, colour, strength, up)


## `who` makes it, or nobody.
func _sound(id: String, at: Vector3, db := 0.0, who := -1) -> void:
	if FightSound.current != null:
		FightSound.current.heard(id, at, db, who)


func _glow(colour: Color) -> StandardMaterial3D:
	if not _glows.has(colour):
		var m := StandardMaterial3D.new()
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		m.albedo_color = colour
		m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
		m.disable_receive_shadows = true
		_glows[colour] = m
	return _glows[colour]


func _hole_texture() -> Texture2D:
	if _hole == null:
		var g := GradientTexture2D.new()
		g.fill = GradientTexture2D.FILL_RADIAL
		g.fill_from = Vector2(0.5, 0.5)
		g.fill_to = Vector2(0.5, 0.0)
		g.gradient = Gradient.new()
		g.gradient.offsets = PackedFloat32Array([0.0, 0.32, 0.45, 1.0])
		g.gradient.colors = PackedColorArray([Color(0.02, 0.02, 0.02, 1), Color(0.03, 0.03, 0.03, 0.95), Color(0.12, 0.11, 0.10, 0.45), Color(0.2, 0.19, 0.18, 0)])
		g.width = 64
		g.height = 64
		_hole = g
	return _hole
