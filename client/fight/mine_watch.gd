class_name MineWatch
extends Node
## The Hale mine for someone who serves time there: the warders' lamps, how near they are to finding
## the player, the draught at the way out, and what to do next. The rules are in
## crates/tl-server/src/fight/warder.rs.

## The most one can carry, grams, as in tl-law.
const MOST := 60000.0
const LAMP := Color("ffe9c4")
## Lamps that throw shadows: only of the nearest warders.
const SHADOWS := 2
## A test world says which one is loose. Everywhere else it has to be found.
const VENTS := {"1": "behind the boarded hatch", "2": "behind the rusted sheet", "3": "behind the torn netting"}
## How many crossings of the old workings have a lamp.
const LAMPS := 9

var by := -1 ## the warder nearest to finding the player
var how := 0.0 ## 0 to 1
var after := false
var low := false ## the player crouches, set by boot.gd
var _warned := false ## they know how to hide
var _fight: Fight
var _entities: Node3D
var _lamps := {}
var _told := "" ## the vent a test world last spoke of
var _lit := [] ## numbers of the lamps that burn in the old workings, or empty before it is known
var _shown := {} ## the same as last drawn, for each place that stands
var _dust: Texture2D


func _init(fight: Fight, entities: Node3D) -> void:
	_fight = fight
	_entities = entities
	process_priority = 100 # after the rigs are posed, or the lamps trail behind their heads


func forget() -> void:
	by = -1
	how = 0.0
	after = false
	_told = ""
	_lit = []


## Whoever serves time covers their lamp as they crouch, which is how the warders miss them.
func hides() -> bool:
	return low and not _fight.prison.is_empty()


func hear(e: Dictionary) -> void:
	match e["type"]:
		"Watched":
			if e["after"] and not after:
				_sound("law/hail", _where(e["by"]))
			elif e["how"] >= 0.4 and how < 0.4 and not after:
				_sound("law/notice")
			if not _warned and not low:
				_warned = true
				_fight.ui.state.notice.emit("Someone may have seen you. Crouch to cover your lamp, keep away from the lamps that burn, and keep still in the dark", "attention")
			by = e["by"]
			how = e["how"]
			after = e["after"]
		"Caught":
			_fight.ui.state.notice.emit("A warder has caught you and brings you back. %d seconds more to serve" % e["more"], "danger")
			by = -1
			how = 0.0
			after = false
		"Lamps":
			_lit = e["lit"]
			_told = ""  # another sentence, even when the same vent is loose again
		"Fast":
			_fight.ui.state.notice.emit("It will not move. There is no air behind it. Another one may be loose", "attention")
		"Draught":
			var which: String = e["point"].get_slice("_", e["point"].count("_"))
			if _fight.ui.state.testing and _told != which:
				_fight.ui.state.notice.emit("Test world: the loose vent this time is %s" % VENTS.get(which, which), "")
			_told = which
			_blow(e["point"])


## Puts out the lamps that are dead this time.
func _light() -> void:
	if _lit.is_empty():
		return
	for place: Place in _entities.places.values():
		if place.place != "hale_prison" or not place.is_built or _shown.get(place) == _lit:
			continue
		_shown = {place: _lit}
		for n in range(1, LAMPS + 1):
			place.show_group("lamp_%d" % n, n in _lit)


## What to do now, for the line at the foot of the view.
static func advice(p: Dictionary) -> String:
	var kg: float = p.get("ore", 0.0) / 1000.0
	if kg <= 0.0:
		return "Dig ore at a seam: your block's dig is south of the street"
	if p["ore"] >= MOST:
		return "You carry all you can. Weigh it in at the gate in the hall"
	return "You carry %d kg. Dig more, or weigh it in at the gate in the hall" % roundi(kg)


func _process(_dt: float) -> void:
	_light()
	var near: Array = []
	for id: int in _entities.people:
		if str(_fight.ui.link.names.get(id, "")).begins_with("Warder "):
			if not _lamps.has(id) or not is_instance_valid(_lamps[id]):
				_lamps[id] = _lamp(_entities.people[id])
			near.append(id)
	for id: int in _lamps.keys():
		if not id in near:
			_lamps.erase(id) # it went with the person
	var camera := get_viewport().get_camera_3d()
	if near.is_empty() or camera == null:
		return
	var far := func(id: int) -> float: return _entities.people[id].global_position.distance_squared_to(camera.global_position)
	near.sort_custom(func(a: int, b: int) -> bool: return far.call(a) < far.call(b))
	for i in near.size():
		var rig: PersonRig = _entities.people[near[i]]
		var lamp: SpotLight3D = _lamps[near[i]]
		lamp.global_transform = UiSuitLamp.on_suit(rig, rig.view_basis())
		lamp.shadow_enabled = i < SHADOWS
		lamp.visible = not rig.is_down()
		UiSuitLamp.shine(rig, lamp.visible)


func _lamp(rig: PersonRig) -> SpotLight3D:
	var lamp := SpotLight3D.new()
	UiSuitLamp.even_out(lamp)
	lamp.light_color = LAMP
	lamp.light_energy = 2.4
	lamp.spot_range = 26.0
	lamp.spot_angle = 30.0
	lamp.spot_angle_attenuation = 0.7
	lamp.shadow_bias = 0.04
	lamp.distance_fade_enabled = true
	lamp.distance_fade_begin = 70.0
	lamp.distance_fade_shadow = 45.0
	# The glass, to be seen from in front.
	var bead := MeshInstance3D.new()
	var ball := SphereMesh.new()
	ball.radius = 0.02
	ball.height = 0.03
	ball.radial_segments = 10
	ball.rings = 5
	var glow := StandardMaterial3D.new()
	glow.albedo_color = Color.BLACK
	glow.emission_enabled = true
	glow.emission = LAMP
	glow.emission_energy_multiplier = 3.0
	ball.material = glow
	bead.mesh = ball
	bead.position.z = 0.03
	bead.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	lamp.add_child(bead)
	rig.add_child(lamp)
	return lamp


func _where(id: int) -> Variant:
	return _entities.people[id].global_position if _entities.people.has(id) else null


func _sound(id: String, at: Variant = null) -> void:
	var director := AudioDirector.current
	if director == null:
		return
	if at == null:
		director.play(id)
	else:
		director.play_at(id, at)


## A breath of air from behind the loose one: a sigh, and grit that drifts off its edges.
func _blow(point: String) -> void:
	for place: Place in _entities.places.values():
		if place.place != "hale_prison":
			continue
		for p: Dictionary in place.points():
			if p["name"] != point:
				continue
			var at := Vector3(p["at"][0], p["at"][1], p["at"][2])
			var way := Basis(Vector3.UP, deg_to_rad(p["yaw"])) * Vector3.BACK
			var hatch: bool = p["moves"]
			# Through a shut hatch comes only a breath along the floor.
			_sound("weather/gust", place.global_transform * (at + Vector3.UP * (0.2 if hatch else 0.8)))
			var grit := _grit(way)
			if hatch:
				grit.amount = 12
				grit.emission_box_extents = Vector3(1.1, 0.03, 0.05)
			place.add_child(grit)
			grit.position = at + (Vector3.UP * 0.08 - way * 0.6 if hatch else Vector3.UP * 0.9 - way * 0.3)
			grit.emitting = true
			get_tree().create_timer(5.0).timeout.connect(grit.queue_free)


func _grit(way: Vector3) -> CPUParticles3D:
	var out := CPUParticles3D.new()
	out.one_shot = true
	out.emitting = false
	out.amount = 26
	out.lifetime = 3.2
	out.explosiveness = 0.25
	out.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	out.emission_box_extents = Vector3(0.45, 0.4, 0.45)
	out.direction = way
	out.spread = 18.0
	out.gravity = Vector3(0, -0.12, 0)
	out.initial_velocity_min = 0.3
	out.initial_velocity_max = 0.9
	out.damping_min = 0.2
	out.damping_max = 0.3
	var speck := QuadMesh.new()
	speck.size = Vector2(0.02, 0.02)
	var look := StandardMaterial3D.new()
	look.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	look.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	look.albedo_color = Color(0.72, 0.7, 0.66, 0.55)
	speck.material = look
	out.mesh = speck
	return out


## An arc round the middle of the view on the side of whoever is about to find the player. It grows
## as they grow sure, and is red once they run after them.
func draw(on_top: Control, centre: Vector2) -> void:
	if how <= 0.0 or not _entities.people.has(by):
		return
	var camera := get_viewport().get_camera_3d()
	if camera == null:
		return
	var way: Vector3 = (_entities.people[by].global_position - camera.global_position) * camera.global_basis.orthonormalized()
	var angle := atan2(way.x, -way.z) - PI / 2
	var half := 0.42
	var colour := UiStyle.danger() if after else UiStyle.attention()
	var full := half * (1.0 if after else how)
	on_top.draw_arc(centre, 104.0, angle - half, angle + half, 24, Color(0, 0, 0, 0.45), 9.0, true)
	on_top.draw_arc(centre, 104.0, angle - full, angle + full, 24, Color(colour, 0.95), 5.0, true)
