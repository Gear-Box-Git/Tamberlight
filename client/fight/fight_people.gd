class_name FightPeople
extends Node
## Guns, armour and injuries on everybody in sight. It holds what the server last said about each
## person, and puts it on their rig as soon as they have one.

## The skeleton's bone for each part an armour piece is made of.
const DOWN := {"Up": 0, "Down": 1, "Pressing": 2, "Still": 3, "GivenUp": 0}
## Seconds to bring a gun up, for people whose hands we are not told about.
const RAISE := 0.35
## Seconds in which a raised gun goes down before it is put away, or before the next is in the hands, and how far.
## The server raises the next one meanwhile, so that one comes sooner. Faster than this the arms cannot follow.
const LOWERS := Vector2(0.28, 0.66)
const LOWERS_FOR_NEXT := Vector2(0.2, 0.47)
## Seconds in which the left hand and the eye find their places on the next one.
const FINDS := 0.25
## Seconds without loading, as the server has it, before the player's own is over.
const LOADS_ON := 0.15
## Most degrees that a gun trails behind its holder's eyes.
const TRAILS := 7.0
const HANDS_UP := [Transform3D(Basis(Vector3.RIGHT, PI / 2), Vector3(-0.32, 1.78, -0.12)), Transform3D(Basis(Vector3.RIGHT, PI / 2), Vector3(0.32, 1.78, -0.12))]


class Someone:
	var body := "" ## which of the four people, for the fit of their armour
	var gun_id := ""
	var parts: Array[String] = []
	var spec := {}
	var hold := "Lowered"
	var pieces: Array = [] ## [id, how worn it is in tenths]
	var paint: Array[Color] = []
	var number := -1
	var looks: Array = [] ## earned by teaching, and on
	var guns: Array = [] ## carried and not in hand: [id, parts]
	var how := "Up"
	var wanted := false
	# What is on the rig now.
	var rig: PersonRig
	var gun: GunModel
	var lit := false ## the lamp on the gun is switched on
	var lamp: GunLamp
	var worn: Array[Node3D] = []
	var earned: Array[Node3D] = []
	var jacket := false
	var packless := false
	var hat: Array[Node3D] = []
	var stow: PackStow
	var sling: GunSling
	var leaving := false ## the gun in hand is about to make way for `gun_id`
	var leaves := 0.0 ## in so many seconds
	var lowers := Vector3.ONE ## of how many, how far down it goes, and how far up it was
	var rehang := false ## the guns on them change then too
	var loads := false ## the server has said that they are loading
	var unloads := 0.0 ## and for how long it has not said so since
	var found := 1.0 ## 0 to 1 since this gun came in the place of another
	var places := [Vector3.ZERO, Vector3.ZERO] ## where the left hand and the eye were on a gun
	var places_before := [Vector3.ZERO, Vector3.ZERO]
	var raised := 0.0
	var aimed := 0.0
	var scoped := false
	var jolt := 0.0
	var looked := Vector3.ZERO ## which way they looked a frame ago
	var trail := Vector2.ZERO ## degrees that the gun is behind, right and up
	var sway := 0.0
	var layer := -1
	var hands_up := false


var _all: Dictionary[int, Someone] = {}
var _entities: Node3D
var _mine := {}
var me := -1 ## this player, or -1


func _init(entities: Node3D) -> void:
	_entities = entities
	if entities.has_signal("changing"):
		entities.connect("changing", _strip)


# What the server says


func hold(id: int, gun: Variant, how_held: String, lit := false) -> void:
	var s := _who(id)
	s.lit = lit
	var name: String = gun[0] if gun != null else ""
	var parts: Array[String] = []
	if gun != null:
		parts.assign(gun[1])
	s.hold = how_held
	if name != s.gun_id or parts != s.parts:
		s.gun_id = name
		s.parts = parts
		s.spec = Game.gun(name, PackedStringArray(parts)) if name != "" else {}
		_put_away(s)


func wear(id: int, pieces: Array, paint: Array[Color] = [], number := -1) -> void:
	var s := _who(id)
	s.pieces = pieces
	s.paint = paint
	s.number = number
	if _entities.has_method("set_armoured"):
		_entities.call("set_armoured", id, PersonClothes.covered_by(pieces.map(func(p: Array) -> String: return p[0])))
	_undress(s)
	if s.rig != null:
		_dress(s)


func scar(id: int, scars: Array) -> void:
	if _entities.has_method("set_scars"):
		_entities.call("set_scars", id, scars)


## Patch, paint and jacket earned by teaching.
func show_looks(id: int, looks: Array) -> void:
	var s := _who(id)
	s.looks = looks
	_undress(s)
	if s.rig != null:
		_dress(s)


## Guns on the back and hip.
func sling(id: int, guns: Array) -> void:
	var s := _who(id)
	s.guns = guns
	if s.leaving:
		s.rehang = true
	elif s.rig != null:
		_hang_guns(s)


func set_how(id: int, value: String) -> void:
	_who(id).how = value


func set_wanted(id: int, value: bool) -> void:
	_who(id).wanted = value


## The player's own gun follows their input, not the server's echo of it.
func mine(hold_now: String, hands: Dictionary, spec: Dictionary) -> void:
	_mine = {"hold": hold_now, "sway": hands["sway"], "aim_s": spec.get("aim_s", 0.3), "loaded": hands.get("loaded", 1), "reloading": hands.get("reloading", false)}


func forget(id: int) -> void:
	if _all.has(id):
		_unlight(_all[id])
	_all.erase(id)


func forget_all() -> void:
	for s: Someone in _all.values():
		_unlight(s)
	_all.clear()


## Whether the lamp on the gun of this person is lit.
func is_lit(id: int) -> bool:
	return _all.has(id) and _all[id].lit


func how(id: int) -> String:
	return _all[id].how if _all.has(id) else "Up"


func is_wanted(id: int) -> bool:
	return _all.has(id) and _all[id].wanted


func spec_of(id: int) -> Dictionary:
	return _all[id].spec if _all.has(id) else {}


func gun_of(id: int) -> GunModel:
	return _all[id].gun if _all.has(id) and is_instance_valid(_all[id].gun) else null


func aimed_of(id: int) -> float:
	return _all[id].aimed if _all.has(id) else 0.0


## Whether the view is from this person's own eyes.
func from_the_eyes(id: int, camera: Camera3D) -> bool:
	var rig: PersonRig = _entities.people.get(id)
	return rig != null and camera.global_position.distance_to(rig.eye_transform().origin) < PersonCamera.HEAD_CLEAR


## Looking through a scope, the player's own gun and hands would be in front of the picture, so they are hidden.
func scoped(id: int, on: bool) -> void:
	var s := _who(id)
	if s.scoped != on and s.rig != null:
		s.scoped = on
		s.rig.visible = not on


func jolt(id: int, degrees: float) -> void:
	_who(id).jolt += degrees


func gun_event(id: int, event: String, value: int, from_pack := false, empty := false) -> void:
	var s := _who(id)
	_take_up(s)
	var g := gun_of(id)
	if g == null:
		return
	if event == "ReloadStarted":
		g.loading.begin(empty, s.spec.get("reload", 2.0) * (GunLoading.FROM_PACK if from_pack else 1.0))
	else:
		g.show_event(event, value, spec_of(id).get("gap", 0.1))


## Where the shot leaves the gun, or the person's chest when they have none that can be seen.
func muzzle(id: int) -> Vector3:
	if _all.has(id):
		_take_up(_all[id])
	var g := gun_of(id)
	if g != null and (g.is_visible_in_tree() or _all[id].scoped):
		return g.point("muzzle").global_position
	var t := Game.transform_of(id)
	return t * Vector3(0.12, 1.35, -0.4)


# Each frame


func step(dt: float, mine_id: int, limbs: Array, camera: Camera3D) -> void:
	me = mine_id
	for id: int in _all:
		var s := _all[id]
		var rig: PersonRig = _entities.people.get(id)
		if rig != s.rig:
			_bare(s)
			s.rig = rig
			s.body = _entities.body_of(id)
			if rig != null:
				_dress(s)
		if rig == null:
			_unlight(s)
			continue
		s.leaves -= dt
		if s.leaves <= 0.0:
			_take_up(s)
		var inside := id == me and from_the_eyes(id, camera)
		_pose(s, dt, id == me, inside)
		_shine(s)
		if id == me:
			# Limbs in the server's order: head, chest, left arm, right arm, left leg, right leg.
			rig.set_hurt(1.0 - limbs[4], 1.0 - limbs[5], 1.0 - limbs[2], 1.0 - limbs[3])
		if s.stow != null:
			var ship: ShipModel = _entities.ships.get(Game.ship_of(id))
			var seat: String = _entities.seats.get(id, "")
			s.stow.room = PackStow.room_behind(ship.data.name, seat) if ship != null and seat != "" else -1.0
		for h in s.hat:
			h.visible = not inside and _entities.has_helmet_on(id)
		# Indoors a jacket shows its back. The suit's own air pack is on again with the helmet, whoever shut it.
		if s.jacket and s.packless == _entities.has_helmet_on(id):
			s.packless = not s.packless
			_cover(s)
		if s.layer != rig.light_layer:
			s.layer = rig.light_layer
			_light(rig.tool_mount(), s.layer)
			for piece in s.worn:
				_light(piece, s.layer)
			for piece: MeshInstance3D in s.earned:
				piece.layers = s.layer
			if s.sling != null:
				for held in s.sling.held():
					_light(held, s.layer)


func _pose(s: Someone, dt: float, own: bool, inside: bool) -> void:
	s.rig.set_down(DOWN[s.how])
	var up := s.how == "GivenUp"
	if up:
		s.rig.set_hands(HANDS_UP[0], HANDS_UP[1])
	elif s.hands_up:
		s.rig.set_hands(null, null)
	s.hands_up = up
	if s.gun == null or s.how != "Up":
		s.rig.clear_gun()
		if s.gun != null:
			s.gun.visible = s.how != "GivenUp"
		s.raised = 0.0
		s.aimed = 0.0
		return
	s.gun.visible = s.rig.get_stance() != 3 # climbing: both hands are on the ladder
	var held: String = "Lowered" if s.leaving else _mine.get("hold", "Lowered") if own else s.hold
	var aim_time: float = maxf(0.12, s.spec.get("aim_s", 0.3))
	if s.leaving:
		s.raised = s.lowers.z * (1.0 - s.lowers.y * smoothstep(0.0, s.lowers.x, s.lowers.x - s.leaves))
	else:
		s.raised = move_toward(s.raised, 0.0 if held == "Lowered" else 1.0, dt * clampf(s.found * 3.0, 0.15, 1.0) / maxf(0.1, s.spec.get("raise_s", RAISE)))
	s.aimed = move_toward(s.aimed, 1.0 if held == "Aiming" and not s.gun.loading.active else 0.0, dt / aim_time)
	s.jolt = lerpf(s.jolt, 0.0, 1.0 - exp(-dt / maxf(0.05, s.spec.get("settle_s", 0.2) * 0.4)))
	var eye := s.gun.eye_shouldered(not inside, s.rig.has_helmet())
	# The sights wander about the eye, just as the server says they do, and a shot throws them up.
	var off: Vector2 = Game.sway(_mine.get("sway", 0.0)) if own else Vector2.ZERO
	if own:
		off += _trail(s, dt)
	var turn := Basis.from_euler(Vector3(deg_to_rad(off.y + s.jolt * 0.35), deg_to_rad(-off.x), 0))
	s.gun.transform = Transform3D(turn, eye - turn * eye + Vector3(0, 0, minf(s.jolt * s.spec.get("shove", 0.01), 0.07)))
	var left := s.gun.to_local(s.gun.point("hand_left").global_position)
	s.found = minf(1.0, s.found + dt / FINDS)
	var k := smoothstep(0.0, 1.0, s.found)
	s.places = [(s.places_before[0] as Vector3).lerp(s.gun.transform * left, k), (s.places_before[1] as Vector3).lerp(eye, k)]
	s.rig.set_gun(s.places[0], s.places[1], smoothstep(0, 1, s.raised), smoothstep(0, 1, s.aimed))
	var l := s.gun.loading
	if own and not s.leaving:
		_own_loading(s, l, dt)
	l.shown = s.gun.visible
	l.own_eyes = inside
	l.step(dt, s.rig.left_mount())
	# As the right hand has it, which the sway of the gun has turned a little.
	s.rig.set_loading(l.turn, l.shift, s.gun.transform * l.hand, turn * l.fingers, turn * l.palm, l.away, l.belt, l.grasp, l.look)
	var w := s.gun.work
	w.step(dt)
	s.rig.set_working(s.gun.transform * w.hand, turn * w.fingers, turn * w.palm, w.away)


## Of their own gun a player knows how many rounds are in it, and when loading was broken off, which nobody else is told.
func _own_loading(s: Someone, l: GunLoading, dt: float) -> void:
	if not l.active:
		s.loads = false
		s.unloads = 0.0
		s.gun.hold_open(_mine.get("loaded", 1) == 0)
	elif _mine.get("reloading", false):
		s.loads = true
		s.unloads = 0.0
	elif s.loads:
		s.unloads += dt
		if s.unloads > LOADS_ON:
			l.stop()


## Heavy guns come round after the eyes do.
func _trail(s: Someone, dt: float) -> Vector2:
	var t: Transform3D = s.rig.eye_transform()
	var now := -t.basis.z
	if s.looked != Vector3.ZERO and s.looked.angle_to(now) < 0.5:
		var was := s.looked * t.basis.orthonormalized() # as the eyes have it now
		s.trail += Vector2(rad_to_deg(atan2(was.x, -was.z)), rad_to_deg(asin(clampf(was.y, -1.0, 1.0))))
	s.looked = now
	s.trail = (s.trail * exp(-dt / maxf(0.01, s.spec.get("lag_s", 0.04)))).limit_length(TRAILS)
	return s.trail * lerpf(1.0, 0.25, s.aimed)


## The lamp goes where the gun is, and out when the gun cannot be seen to be held.
func _shine(s: Someone) -> void:
	var part := GunLamp.part_of(s.parts)
	# A gun hidden behind the glass of a scope is still held.
	if not s.lit or part == "" or s.gun == null or s.how != "Up" or not (s.gun.visible or s.scoped):
		_unlight(s)
		return
	if s.lamp == null:
		s.lamp = GunLamp.new(part, s.spec.get("light", 30.0))
		add_child(s.lamp)
	s.lamp.follow(s.gun, part)


func _unlight(s: Someone) -> void:
	if is_instance_valid(s.lamp):
		s.lamp.queue_free()
	s.lamp = null


# On and off


func _who(id: int) -> Someone:
	if not _all.has(id):
		_all[id] = Someone.new()
	return _all[id]


func _dress(s: Someone) -> void:
	var skeleton := s.rig.get_skeleton()
	if skeleton == null:
		return
	# Someone in everyday clothes shows them and nothing else. Entities puts them on.
	if _entities.has_method("in_clothes") and _entities.call("in_clothes", _all.find_key(s)):
		s.jacket = false
		s.packless = false
		s.rig.set_pack_width(0.0)
		s.layer = -1
		_hang_guns(s)
		return
	# The shared suit's own plates and pack never show on someone dressed from a locker. Its boots and helmet do
	# until they have others, because the pressure suit has no feet and nobody goes out without a helmet.
	var slots := s.pieces.map(func(p: Array) -> String: return p[0].get_slice("_", 2))
	# Armour goes over a jacket, so the jacket stays off under it. A bought pack hangs over it.
	s.jacket = EarnedLooks.one(s.looks, "jacket") != "" and not ("chest" in slots or "arms" in slots)
	s.packless = s.jacket and not _entities.has_helmet_on(_all.find_key(s))
	var scheme := EarnedLooks.one(s.looks, "paint")
	var paint := s.paint if scheme == "" else EarnedLooks.paint(scheme)
	EarnedLooks.paint_suit(s.rig, scheme)
	EarnedLooks.trim_suit(s.rig, s.body, s.jacket)
	for p: Array in s.pieces:
		var w: PackedStringArray = p[0].split("_")
		if w[2] == "pressure":
			SuitLook.dress(s.rig, w[0])
		# Suits worn under the armour have no model of their own.
		if not w[2] in ArmourModel.SLOTS or not ResourceLoader.exists(ArmourModel.FILE % [w[0], w[1], w[2]]):
			continue
		var made := ArmourModel.wear(skeleton, ArmourModel.BONES, w[0], w[1], w[2], paint, GearStage.wear_shown(1.0 - p[1] / 10.0), 0.05, s.body, s.number, s.looks)
		s.worn.append_array(made)
		if w[2] == "helmet":
			s.hat.append_array(made)
		elif w[2] == "pack":
			s.stow = PackStow.new()
			s.rig.add_child(s.stow)
			s.stow.set_up(s.rig, made)
	s.rig.set_pack_width(s.stow.width() if s.stow != null else 0.0)
	# Some arms leave the shoulder bare. The patch is on the suit then.
	if not s.worn.any(func(n: Node3D) -> bool: return n.find_child("shoulder_l", true, false) != null):
		s.earned = EarnedLooks.wear(skeleton, s.body, s.looks, "jacket" if s.jacket else "suit" if s.pieces else "plates")
	_cover(s)
	s.layer = -1
	_hang_guns(s)


## Which parts of the shared suit are hidden by what is over them.
func _cover(s: Someone) -> void:
	var covered := PackedStringArray(["plates", "pack"] if s.pieces else ["plates"] if s.jacket else [])
	for p: Array in s.pieces:
		if ResourceLoader.exists(ArmourModel.FILE % Array(p[0].split("_"))):
			covered.append_array(ArmourModel.COVERS.get(p[0].get_slice("_", 2), []))
	if s.packless:
		covered.append("pack")
	s.rig.set_covered(covered)


func _hang_guns(s: Someone) -> void:
	s.rehang = false
	if is_instance_valid(s.sling):
		s.sling.free()
	s.sling = null
	if not s.guns.is_empty() and s.rig.get_skeleton() != null:
		s.sling = GunSling.new()
		s.rig.add_child(s.sling)
		s.sling.set_up(s.rig, s.guns, s.worn)
	s.layer = -1


func _undress(s: Someone) -> void:
	if is_instance_valid(s.sling):
		s.sling.free()
	s.sling = null
	# It may be holding the pack, so it goes after.
	for n in s.worn + s.earned:
		if is_instance_valid(n):
			n.queue_free()
	s.earned = []
	if is_instance_valid(s.stow):
		s.stow.queue_free()
	s.stow = null
	s.worn.clear()
	s.hat.clear()


## One gun does not turn into another before their face: it is lowered first.
func _put_away(s: Someone) -> void:
	if not is_instance_valid(s.gun) or s.how != "Up" or not s.gun.visible:
		_drop_gun(s)
	elif not s.leaving:
		s.gun.loading.stop()
		s.gun.work.call_off()
		s.leaving = true
		var how := LOWERS if s.gun_id == "" else LOWERS_FOR_NEXT
		s.lowers = Vector3(how.x * lerpf(0.3, 1.0, s.raised), how.y, s.raised)
		s.leaves = s.lowers.x


## The gun that they have now is in their hands from here on.
func _take_up(s: Someone) -> void:
	var before: GunLoading = s.gun.loading if s.leaving and is_instance_valid(s.gun) else null
	var worked: GunWork = s.gun.work if before != null else null
	if s.leaving:
		var up := s.raised if s.gun_id != "" else 0.0
		_drop_gun(s)
		s.raised = up # the next one comes up from there
		s.places_before = s.places
		s.found = 0.0 if s.gun_id != "" else 1.0
	if s.rig == null:
		return
	if s.rehang:
		_hang_guns(s)
	if s.gun == null and s.gun_id != "":
		s.gun = GunModel.new()
		s.rig.tool_mount().add_child(s.gun)
		s.gun.build(s.gun_id, s.parts)
		s.gun.set_feed(s.spec.get("feed", "Magazine"), s.spec.get("ammo", ""))
		if before != null:
			s.gun.loading.carry_on(before)
			s.gun.work.carry_on(worked)
		s.layer = -1


func _drop_gun(s: Someone) -> void:
	_unlight(s)
	s.leaving = false
	s.found = 1.0
	if is_instance_valid(s.gun):
		s.gun.loading.stop() # what the hand carries is not the gun's child
		s.gun.queue_free()
	s.gun = null
	s.raised = 0.0
	s.aimed = 0.0


## Everything comes off before the bones it hangs on are swapped. The next step puts it on again.
func _strip(id: int) -> void:
	if _all.has(id):
		_bare(_all[id])
		_all[id].rig = null


func _bare(s: Someone) -> void:
	_undress(s)
	_drop_gun(s)


static func _light(of: Node, layer: int) -> void:
	for m: VisualInstance3D in of.find_children("*", "VisualInstance3D", true, false):
		m.layers = layer


## What someone left behind when they died.
static func pack() -> Node3D:
	var root := (load(ArmourModel.FILE % ["dray", "medium", "pack"]) as PackedScene).instantiate() as Node3D
	GearLook.dress(root, [], 0.4, 0.3)
	# The model hangs on a standing back. Lay it on the ground.
	var hold := Node3D.new()
	hold.add_child(root)
	root.transform = Transform3D(Basis(Vector3.RIGHT, -PI / 2), Vector3(0, 0.25, 1.3))
	return hold
