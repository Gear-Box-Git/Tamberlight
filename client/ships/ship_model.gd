class_name ShipModel
extends Node3D
## One ship on screen: models, moving parts, lamps, glow and screens. See README.md.
## Everything comes from the ship's folder. No ship or part is named here.

## Engine output for a kind ("main", "lift", "small") changed. Level is 0..1.
signal engine_level_changed(kind: StringName, level: float)

## Light layer of the rooms. Lamps in rooms light only this layer, so they do not shine through the hull.
## Put people and things aboard on it with light_inside().
const INSIDE_LAYER := 1 << 10
const OUTSIDE_LAYER := 1
## The most detailed outside of a ship nobody here is aboard. A place's lamps leave it out of their shadows and take
## SHADE_LAYER, the next level again, which nothing else sees: four hangar lamps draw it each time somebody walks by.
const NOOK := 3.0          ## A lamp that reaches no further, over a sink or a button, is lit only for half as far as the rooms are drawn.
const DETAIL_LAYER := 1 << 12
const SHADE_LAYER := 1 << 13
## The outside of the ship you are aboard, so a belly camera can leave it out and still show other ships. A place's
## lamps take SHADE_LAYER for it too.
const OWN_HULL_LAYER := 1 << 11
## A 40 m ship changes detail at these distances. Longer ships change farther off.
const LEVEL_ENDS := [120.0, 600.0]
const LEVEL_OVERLAP := 1.04
const COVER_SECONDS := 1.2
## Covers stay open this long after the lift engines stop, so hovering does not make them flap.
const COVER_WAIT := 2.0
const HEAT_FROM := 700.0
const HEAT_FULL := 1500.0
const HEATED := ["tile", "tilegrey"]
const BLINKING := &"nav"
## More soft light for ships whose rooms are black carbon or dark leather, which swallow it: as many times as much.
const SOFTER := {"relay": 3.0, "arc_44": 2.6, "meridian": 1.5, "fry": 1.7, "linnet": 1.7, "mastiff": 1.4}
const ROOM_SOFT := 0.4                          # soft light of a room, which its probe gives
const DARK_SOFT := 0.1                          # how much of that, is left once its lamps are out. _light_reflections sees to the reflections
const COCKPIT_SOFT := 0.5                        # soft light of a cockpit, which has few lamps so that one can see out
## Red lamps and strips. Off until set_lights(&"alarm", true).
const ALARM := &"alarm"
## Doors over a hold that is open to the sky.
const ROOF_DOORS := "bay_top"
const BLINK_ON := 0.15
const BLINK_OFF := 1.1
## Parts of the inside with this start are small fittings, one part for each room.
const SMALL := "small_"
## And parts with this start are the rest of a room. Older models have none, and are always drawn whole.
const ROOM := "room_"
const VIEW_EDGE := 0.05                          # rooms this far beyond the edge of the picture are drawn too, as a share of it
## By quality level, 0 to 3. Two is the look the ships were made for.
const SMALL_REACH := [3.0, 9.0, 16.0, INF]       # metres beyond the room at which small fittings appear
const NEAR_MODEL := [0.6, 0.8, 1.0, 1.5]         # how far out the most detailed outside is kept
const FINE_SHADOW := 0.5                         ## The part of that within which its exact shape casts the shadow. Ultra keeps it all the way.
const CABIN_SHADOWS := [0, 0, 1, 3]              # nearest cabin lamps that cast shadows
const OUTSIDE_SHADOWS := [0, 1, 1, 2]
const WICK_ROD := &"wick_rod"
const WICK_COLD := Color("a8a69e")
const WICK_LIT := Color("facb95")
const SETTLE := 10                               # looks round before rooms out of sight go dark
const STAND_IN_LAYER := 1 << 20                  # plain boxes only the reflections see. No camera looks at it
const FILL_LAYER := 1 << 21                      # lights only the reflections see
const REAL_ROOMS := INSIDE_LAYER | FILL_LAYER    # what a probe looks at once the ship rests
const FILL := 1.4                                # a probe's picture has no soft light of its own, so mirrors came out far darker than the room
const SHADE_MOST := 0.95                         # how dark the ground gets under the middle of a hull
const SHADE_DEPTH := 3.0                         # metres below the wheels where the patch ends, give or take
const SHADE_OVER := 0.25                         # and how far above them it starts
const STAND_IN := preload("res://ships/stand_in.gdshader")
const STILL := 10                                # looks round without moving, a tenth of a second each, before the rooms reflect themselves
const PROBES_FROM := 2                           # "lighting" level at which rooms reflect themselves
const PANELS_FROM := 3                           # and at which their lamps are long panels with soft shadows
const PANEL_REACH := 3.9                         # lamps that reach less are small ones, and stay points
const PANEL_SIZE := Vector2(0.2, 0.042)          # for each metre a lamp reaches
const PANEL_ENERGY := 1.8                        # as bright on the floor as the point it stands in for
const PANEL_FILL := 0.4                          # what is left of the point, for ceilings and the backs of things
const QUALITY := "res://ui/settings/quality.gd"
const LAMP_SHADER := preload("lamp.gdshader")
const THROAT_SHADER := preload("throat.gdshader")
const WORN_SUIT := preload("worn_suit.tres")     # empty suits in lockers wear the pictures of the suit people wear
const MAX_LAMPS := 96
const MAX_ENGINES := 48


## A value on its way somewhere: a motion group, or an engine or heat level.
class Mover:
	var value := 0.0
	var from := 0.0
	var target := 0.0
	var time := 0.0
	var seconds := 0.0
	var wait := 0.0
	var smooth := false
	var moving := false
	var low := 0.0
	var high := 1.0
	var parts: Array[int] = []
	## Called with the value after each change. Empty for motion groups.
	var changed: Callable

	func step(delta: float) -> void:
		if wait > 0.0:
			wait -= delta
			return
		time += delta
		if time >= seconds:
			value = target
			moving = false
			return
		var k := time / seconds
		value = lerpf(from, target, k * k * (3.0 - 2.0 * k) if smooth else k)


class Motion:
	var mover: Mover
	var turns: bool
	var axis: Vector3
	var amount: float
	var start: float
	var per_value: float
	var low: float
	var rest: float


class Part:
	## The same part in every detail level that has it.
	var nodes: Array[Node3D] = []
	var origin: Vector3
	var motions: Array[Motion] = []
	## Wheels and legs that fold in behind doors: out of sight, and not drawn, while this stands at 0.
	var behind: Mover


var data: ShipData
## ShipVisible.mode as last given.
var mode: Variant
## Lift engines switched on, even at no thrust: keeps their covers open.
var lift_armed := false:
	set(on):
		lift_armed = on
		_move_covers(COVER_SECONDS)

var _movers: Dictionary[StringName, Mover] = {}
var _active: Array[Mover] = []
var _parts: Array[Part] = []
var _shades: Array[MeshInstance3D] = []  # simpler outsides again, only for their shadows
var _near_shades := 0  # the first of them, for lamps near by
var _levels: Array[Node3D] = []
var _rooms: Node3D
var _aboard := false
var _detail := 2
var _shadows := 2
var _lighting := 2
var _probes: Array[ReflectionProbe] = []
var _all_rooms: ReflectionProbe
var _ground_shade: Decal
static var _no_sky: ImageTexture           # as occlusion, roughness and metal: none of the light of the sky, and too rough for a lamp to glare
static var _shade_rows := {}              # [middle x, middle z, width, length] by ship
var _stand_in: ShaderMaterial
var _lamp_groups: Dictionary[StringName, bool] = {}  # those with lamps in the rooms
var _was_at := Transform3D.IDENTITY
var _still := 0                          # looks round since the ship last moved
var _dark := false                       # the rooms' lamps were out when their reflections were caught
var _look: Timer
var _looks := 0
var _plan: ShipRooms
## Small fittings by the number of their room, on models that do not come apart by rooms: hidden while it is out of sight.
var _small_parts: Dictionary[int, Array] = {}
## Rooms the camera can see, in the order of data.rooms.
var _in_sight := PackedByteArray()
## Draw every room, whatever is in sight. For pictures taken by a camera that is not the player's.
var draw_every_room := false:
	set(on):
		draw_every_room = on
		_hide_rooms()
## Parts of each room, in the order of data.rooms. Empty if this model does not come apart by rooms.
var _room_parts: Array[Array] = []
## Rooms being drawn.
var _drawn := PackedByteArray()
var _drawn_for := Vector3.INF
var _drawn_view := PackedVector3Array()
var _lamp_room := PackedInt32Array()
var _make_up := PackedFloat32Array()
var _seen := false

var _turrets: Array[ShipTurret] = []
var _guns: Dictionary[StringName, ShipTurret] = {}
var _swinging := false

var _throttle: Mover
var _lift: Mover
var _heat: Mover
var _dim: Mover
var _dimmed := 0.0
var _ends: Vector2                          # z of the tail and of the nose
var _wick: StandardMaterial3D
var _covers: Array[Mover] = []
var _flaps: Array[Mover] = [null, null]
var _flap_max: Array[float] = [1.0, 1.0]

var _points: Dictionary[StringName, Array] = {}
var _engine_level: Dictionary[StringName, float] = {}
var _engine_levels := PackedFloat32Array()
var _throats: Array[ShaderMaterial] = []

var _lamps: Array[Light3D] = []
var _panels: Dictionary[int, AreaLight3D] = {}  # by number of the lamp, only on the best level
var _lamp_levels := PackedFloat32Array()
var _lamp_faces: Array[ShaderMaterial] = []
var _lights_on: Dictionary[StringName, bool] = {}
var _blink: Timer
var _blink_lit := true

var _tiles: Array[BaseMaterial3D] = []
var _panes: Array[MeshInstance3D] = []
var _screens: Dictionary[StringName, StandardMaterial3D] = {}
var _screen_dim := Color(0.012, 0.02, 0.024)


## A new ship, everything shut and stowed (every group at 0), cabin lamps on, outside lamps off.
## Null, with an error, if the ship is missing.
static func create(ship: String) -> ShipModel:
	var d := ShipData.load_ship(ship)
	var f := ShipFiles.load_ship(ship) if d else null
	if f == null:
		return null
	var m := ShipModel.new()
	m._build(d, f)
	return m


# ---------------------------------------------------------------- moving parts

func has_group(group: StringName) -> bool:
	return _movers.has(group)


## Where a group is now.
func group_value(group: StringName) -> float:
	return _movers[group].value if _movers.has(group) else 0.0


## Jump to a pose. 0 is shut or stowed, 1 open or out. Flaps, rudders and sticks run -1..1.
## A ship without that group ignores it, so callers need not ask first.
func set_group(group: StringName, value: float) -> void:
	move_group(group, value, 0.0)


## Move smoothly from wherever the group is now.
func move_group(group: StringName, target: float, seconds: float) -> void:
	if _movers.has(group):
		_send(_movers[group], target, seconds, true)


## Open or shut a door in the time its data gives, less if it is already part way.
## `docked`: on a station's port, where only the leaf opens and folded steps move out of the way. That
## has a motion of its own, dock_side for door_side, in ships whose door has steps.
func set_door(door_name: String, open: bool, docked := false) -> void:
	var d := data.door(door_name)
	if d.is_empty():
		push_warning("%s has no door '%s'" % [data.name, door_name])
		return
	var dock: StringName = String(d.group).replace("door_", "dock_")
	if dock != d.group and _movers.has(dock): # a bay ramp has no such name, and only the one motion
		var out := 1.0 if open and docked else 0.0
		move_group(dock, out, d.seconds * absf(out - group_value(dock)))
		open = open and not docked
	var to := 1.0 if open else 0.0
	move_group(d.group, to, d.seconds * absf(to - group_value(d.group)))


## Take what the server says everyone can see: a Dictionary or object with the fields of ShipVisible.
## Missing fields are left alone. Call it for each update; the ship glides to it over `seconds`,
## a little longer than the gap between updates. The first call, or seconds = 0, jumps.
func apply_visible(v: Variant, seconds := 0.1) -> void:
	if not _seen:
		_seen = true
		seconds = 0.0
	var x: Variant = v.get("mode")
	if x != null:
		mode = x
	_follow(_throttle, v.get("throttle"), seconds)
	_follow(_lift, v.get("lift"), seconds)
	_follow(_heat, v.get("skin_temp"), seconds)
	_follow(_dim, v.get("dimmed"), seconds)
	_follow(_movers.get(&"gear"), v.get("gear"), seconds)
	_follow(_movers.get(&"panels"), v.get("panels"), seconds)
	x = v.get("flaps")
	if x != null:
		for i in 2:
			_follow(_flaps[i], x[i] / _flap_max[i], seconds)
	_move_covers(COVER_SECONDS if seconds > 0.0 else 0.0)


func _process(delta: float) -> void:
	for i in range(_active.size() - 1, -1, -1):
		if i >= _active.size():                 # a listener stopped some of them
			continue
		var m := _active[i]
		m.step(delta)
		if not m.moving:
			_active.remove_at(i)
		_show(m)
	if _swinging:
		_swinging = false
		for t in _turrets:
			_swinging = _step_turret(t, delta) or _swinging
	if _active.is_empty() and not _swinging:
		set_process(false)


# ---------------------------------------------------------------- turrets

## Names of the guns this model can aim, as in data/systems with _ for spaces.
func turret_names() -> Array[StringName]:
	return _guns.keys()


## Point a turret along `way` (ship coordinates), or fold it away with null. Call it for each update from the server.
## Takes the name from data/systems ("turret 1"). A ship whose model has no such turret ignores it.
func aim_turret(turret: String, way: Variant) -> void:
	var gun := StringName(turret.replace(" ", "_"))
	if not _guns.has(gun):
		return
	_guns[gun].set_want(gun, way if way != null else Vector3.ZERO)
	_swinging = true
	set_process(true)


## Mouth of the barrel in ship coordinates, -Z the way it fires, for flashes and shots. Null without that turret.
func turret_muzzle(turret: String) -> Variant:
	var gun := StringName(turret.replace(" ", "_"))
	return _guns[gun].muzzle(gun) if _guns.has(gun) else null


func _step_turret(t: ShipTurret, delta: float) -> bool:
	var called := StringName(t.data.name)
	var m: Mover = _movers.get(called)
	t.out = m.value if m else 1.0
	if t.want != Vector3.ZERO and t.out < 1.0:
		move_group(called, 1.0, ShipTurret.FOLD_SECONDS * (1.0 - t.out))
		return true
	if t.step(delta):
		return true
	if t.want == Vector3.ZERO and m and m.target > 0.0:
		move_group(called, 0.0, ShipTurret.FOLD_SECONDS)
	return false


func _build_turrets() -> void:
	for d in data.turrets:
		var t := ShipTurret.new()
		t.data = d
		for root in _levels:
			t.turning.append_array(root.find_children(d.turn, "Node3D", true, false))
			t.tilting.append_array(root.find_children(d.gun, "Node3D", true, false))
		_turrets.append(t)
		for g: Dictionary in d.guns:
			_guns[StringName(g.name)] = t


func _follow(m: Mover, target: Variant, seconds: float) -> void:
	if m != null and target != null:
		_send(m, target, seconds, false)


func _send(m: Mover, target: float, seconds: float, smooth: bool, wait := 0.0) -> void:
	target = clampf(target, m.low, m.high)
	if seconds > 0.0 and m.target == target and (m.moving or m.value == target):
		return                                  # already there or on the way
	m.from = m.value
	m.target = target
	m.time = 0.0
	m.seconds = seconds
	m.smooth = smooth
	m.wait = wait
	if seconds <= 0.0:
		m.value = target
		if m.moving:
			m.moving = false
			_active.erase(m)
		_show(m)
	elif not m.moving:
		m.moving = true
		_active.append(m)
		set_process(true)


func _show(m: Mover) -> void:
	_drawn_for = Vector3.INF                    # a door may show or hide a room
	for i in m.parts:
		_pose(_parts[i])
	if m.changed.is_valid():
		m.changed.call(m.value)
	elif _ground_shade and m == _movers.get(&"gear"):
		_darken_ground(m.value)


func _pose(p: Part) -> void:
	var at := p.origin
	var q := Quaternion.IDENTITY
	for m in p.motions:
		var by := m.amount * (clampf((m.mover.value - m.start) * m.per_value, m.low, 1.0) - m.rest)
		if m.turns:
			q = q * Quaternion(m.axis, by)
		else:
			at += m.axis * by
	var t := Transform3D(Basis(q), at)
	for n in p.nodes:
		n.transform = t
		if p.behind:
			n.visible = p.behind.value > 0.001


func _move_covers(seconds: float) -> void:
	var open := lift_armed or _lift.target > 0.0
	for c in _covers:
		_send(c, 1.0 if open else 0.0, seconds, true, 0.0 if open else COVER_WAIT)


# ---------------------------------------------------------------- engines

## Marks at the nozzle mouths, -Z along the flame. For flames, dust and sound.
func engine_points(kind: StringName) -> Array[EnginePoint]:
	var out: Array[EnginePoint] = []
	out.assign(_points.get(kind, []))
	return out


## Output now, 0..1. "main" and "lift" follow apply_visible.
func engine_level(kind: StringName) -> float:
	return _engine_level.get(kind, 0.0)


## For kinds the server does not send, such as "small", and for tools.
func set_engine_level(kind: StringName, level: float) -> void:
	if not _points.has(kind) or _engine_level[kind] == level:
		return
	_engine_level[kind] = level
	for i in mini(data.engines.size(), MAX_ENGINES):
		if data.engines[i].kind == kind:
			_engine_levels[i] = level
	for t in _throats:
		t.set_shader_parameter(&"levels", _engine_levels)
	engine_level_changed.emit(kind, level)


func _set_heat(kelvin: float) -> void:
	var t := clampf((kelvin - HEAT_FROM) / (HEAT_FULL - HEAT_FROM), 0.0, 1.0)
	var c := Color(1.0, 0.04, 0.0).lerp(Color(1.0, 0.3, 0.05), t)
	for m in _tiles:
		m.emission = c
		# Soft enough that the tiles still show, and that the air in front makes the nose the brightest.
		m.emission_energy_multiplier = t * t * 0.5


# ---------------------------------------------------------------- lamps

func light_groups() -> Array[StringName]:
	return _lights_on.keys()


## Switch a group of lamps, and the glowing faces beside them. The "nav" group blinks.
func set_lights(group: StringName, on: bool) -> void:
	if not _lights_on.has(group):
		return
	_lights_on[group] = on
	if group == BLINKING:
		_blink_lit = true
		_blink.wait_time = BLINK_ON
		_blink.autostart = on                   # for when it is switched on before it is in the tree
		if on and is_inside_tree():
			_blink.start()
		elif not on:
			_blink.stop()
	_light(group, on)
	if group == &"cabin":
		_soften()


## How many lamps may cast shadows: inside the ones nearest the camera, outside those that reach farthest, such as landing lights. Each is costly.
func set_lamp_shadows(inside: int, outside: int) -> void:
	var rooms: Array[int] = []
	var hull: Array[int] = []
	for i in _lamps.size():
		var l := _lamps[i]
		if l.light_cull_mask & INSIDE_LAYER == 0:
			if data.lamps[i].group == BLINKING:  # each blink would draw its shadow anew
				_shadow(l, false)
			else:
				hull.append(i)
		elif l.visible:
			rooms.append(i)
		else:
			_cast_shadow(i, false)
	hull.sort_custom(func(a: int, b: int) -> bool: return data.lamps[a].range > data.lamps[b].range)
	for n in hull.size():
		_shadow(_lamps[hull[n]], n < outside)
	var camera := get_viewport().get_camera_3d() if is_inside_tree() else null
	if inside <= 0 or camera == null:
		for i in rooms:
			_cast_shadow(i, false)
		return
	var eye := to_local(camera.global_position)
	rooms.sort_custom(func(a: int, b: int) -> bool:
		return _lamps[a].position.distance_squared_to(eye) < _lamps[b].position.distance_squared_to(eye))
	for n in rooms.size():
		_cast_shadow(rooms[n], n < inside)


func _cast_shadow(i: int, on: bool) -> void:
	_shadow(_lamps[i], on and not _panels.has(i))
	if _panels.has(i):
		_shadow(_panels[i], on)


## Saying the same again makes Godot draw the shadow anew, with everything in it.
static func _shadow(l: Light3D, on: bool) -> void:
	if l.shadow_enabled != on:
		l.shadow_enabled = on


## On the best level a room's lamps are long panels, as their faces are: soft shadows, and a bar of light in glass and
## steel. A panel shines only down, so a little of the point is left beside it.
func _place_panels() -> void:
	var wanted := _aboard and _lighting >= PANELS_FROM
	if wanted != _panels.is_empty():
		return
	for i: int in _panels:
		_lamps[i].light_specular = 0.5
		_panels[i].free()
	_panels.clear()
	if wanted:
		for i in _lamps.size():
			var l := _lamps[i] as OmniLight3D
			if l == null or _lamp_room[i] < 0 or data.lamps[i].group != "cabin" or l.omni_range < PANEL_REACH:
				continue
			var p := AreaLight3D.new()
			p.name = "Panel"
			p.basis = Basis(Vector3.RIGHT, -PI / 2)
			p.area_size = PANEL_SIZE * l.omni_range
			p.area_range = l.omni_range * 1.5
			p.light_volumetric_fog_energy = (1.0 - PANEL_FILL) / PANEL_ENERGY     # as much in the air as the point gave
			p.light_color = l.light_color
			p.light_cull_mask = l.light_cull_mask
			p.shadow_caster_mask = l.shadow_caster_mask
			l.light_specular = 0.0
			l.add_child(p)
			_panels[i] = p
	for i in _lamps.size():
		_show_lamp(i)


## The rooms' lamps light people and ships that are not aboard too: for a wreck, which is a place and not a ship.
func light_everyone() -> void:
	for l: Light3D in find_children("*", "Light3D", true, false):
		if l.light_cull_mask & INSIDE_LAYER != 0:
			l.light_cull_mask |= OUTSIDE_LAYER | DETAIL_LAYER | OWN_HULL_LAYER | VfxKit.AIR_LAYER
			l.shadow_caster_mask |= OUTSIDE_LAYER | DETAIL_LAYER


## Put a person or thing on the rooms' lamps when it comes aboard, and back when it leaves.
static func light_inside(node: Node, aboard: bool) -> void:
	var all := node.find_children("*", "GeometryInstance3D", true, false)
	all.append(node)
	for n in all:
		if n is GeometryInstance3D:
			n.layers = INSIDE_LAYER if aboard else OUTSIDE_LAYER


## A lamp costs something for everything within its reach, walls or not, so only rooms in sight are lit.
## Their glowing faces stay on. From outside every room counts as in sight.
func _show_lamp(i: int) -> void:
	var room := _lamp_room[i]
	var group := StringName(data.lamps[i].group)
	_lamps[i].visible = _lights_on[group] and (group != BLINKING or _blink_lit) and (room < 0 or _in_sight[room] == 1)
	var energy: float = data.lamps[i].energy * _still_lit(data.lamps[i].pos.z)
	if group == BLINKING and Soften.on():
		energy *= Soften.DIM
	if room >= 0 and _in_sight.has(0):
		energy *= _make_up[room]
	_lamps[i].light_energy = energy * (PANEL_FILL if _panels.has(i) else 1.0)
	_lamps[i].visible = _lamps[i].visible and energy > 0.0
	if _panels.has(i):                            # its child, so it goes on and off with it
		_panels[i].light_energy = energy * PANEL_ENERGY


## 1 for lamps at this z that the Wick leaves alone, 0 for those it has put out, and between as they fail.
func _still_lit(z: float) -> float:
	var place := clampf((_ends.x - z) / (_ends.x - _ends.y), 0.0, 1.0)
	return clampf((place - _dimmed * 1.05) / 0.05 + 1.0, 0.0, 1.0)


func _set_dimmed(v: float) -> void:
	_dimmed = v
	for f in _lamp_faces:
		f.set_shader_parameter(&"dimmed", v)
	for i in _lamps.size():
		_show_lamp(i)
	_soften()


## The soft light of each room goes down with its lamps. Its reflections are caught again: see _light_reflections.
func _soften() -> void:
	var on: bool = _lights_on.get(&"cabin", true)
	var all: Array[ReflectionProbe] = _probes.duplicate()
	if _all_rooms:
		all.append(_all_rooms)
	for p in all:
		var left := lerpf(DARK_SOFT, 1.0, _still_lit(p.position.z) if on else 0.0)
		p.ambient_color_energy = p.get_meta(&"soft") * left
		if p.has_node(^"Fill"):
			(p.get_node(^"Fill") as Light3D).light_energy = p.ambient_color_energy * FILL


## The rod of a Wick drive: 0 plain grey glass, 1 as bright as it gets. Ships without one ignore it.
func set_wick(level: float) -> void:
	if _wick:
		_wick.albedo_color = WICK_COLD.lerp(WICK_LIT, minf(level * 4.0, 1.0))
		_wick.emission_energy_multiplier = level * 8.0


## Several times a second while aboard.
## Godot draws a probe's six sides again each time the probe has moved, which aboard a flying ship was every eighth frame,
## with everything in every room. So a ship under way has plain boxes for her mirrors, and her real rooms once she rests.
func _notification(what: int) -> void:
	if what == NOTIFICATION_TRANSFORM_CHANGED and _aboard and global_transform != _was_at:
		_was_at = global_transform
		if _still >= STILL:
			_reflect(STAND_IN_LAYER)
		_still = 0


func _reflect(layer: int) -> void:
	for p in _probes + [_all_rooms]:
		if p:
			p.cull_mask = layer


## Lets the reflections follow the lamps. Real rooms are caught again, by way of the stand-ins.
func _light_reflections() -> void:
	var dark := not _lights_on.keys().any(func(g: StringName) -> bool: return g != ALARM and _lights_on[g] and _lamp_groups.has(g)) or _dimmed > 0.9
	if dark == _dark or _stand_in == null:
		return
	_dark = dark
	_stand_in.set_shader_parameter(&"lit", 0.03 if dark else 1.0)
	_reflect(STAND_IN_LAYER)
	_still = mini(_still, STILL - 2)


func _look_round() -> void:
	if _aboard:
		_light_reflections()
		_still = mini(_still + 1, STILL)
		if _still == STILL and _all_rooms and _all_rooms.cull_mask != REAL_ROOMS:
			_reflect(REAL_ROOMS)
	var camera := get_viewport().get_camera_3d() if is_inside_tree() else null
	if camera and _aboard:
		_looks += 1
		if _looks > SETTLE:                       # the light of all rooms is caught first, with every lamp on
			see_rooms_from(to_local(camera.global_position))
	if _looks % 5 == 0:
		_place_shadows()


## Light the rooms in sight of a point in ship coordinates: its own, and those through doors that are not shut.
func see_rooms_from(point: Vector3) -> void:
	_see(_plan.seen_from(point, _ajar))


## Light them all: for a picture of the whole ship cut open.
func see_every_room() -> void:
	var all := PackedByteArray()
	all.resize(data.rooms.size())
	all.fill(1)
	_see(all)


func _ajar(door: StringName) -> bool:
	return door_open(door) > 0.0


## How far a door's group is open. At a station's port it moves by another: dock_side for door_side.
func door_open(door: StringName) -> float:
	return maxf(group_value(door), group_value(door.replace("door_", "dock_")))


## Draw only the rooms in sight of a point in ship coordinates. Those out of sight still cast shadows.
## view: corners of the picture, ahead of the point, to leave out what is beyond its edges too.
func draw_rooms_from(point: Vector3, view := PackedVector3Array()) -> void:
	if _room_parts.is_empty() or (point == _drawn_for and view == _drawn_view):
		return
	_drawn_for = point
	_drawn_view = view
	_draw_rooms(_plan.drawn_from(point, _ajar, view))


## Just before each picture, so a room is there the moment a door starts to open or the camera turns to it.
func _hide_rooms() -> void:
	if _room_parts.is_empty():
		return
	var camera := get_viewport().get_camera_3d() if is_inside_tree() else null
	if draw_every_room or not _aboard or _looks <= SETTLE or camera == null:
		_draw_rooms(PackedByteArray())
		return
	var here := global_transform.affine_inverse()
	var view := PackedVector3Array()
	if camera.projection == Camera3D.PROJECTION_PERSPECTIVE:
		var size := get_viewport().get_visible_rect().size
		for corner: Vector2 in [Vector2(-VIEW_EDGE, -VIEW_EDGE), Vector2(1 + VIEW_EDGE, -VIEW_EDGE), Vector2(1 + VIEW_EDGE, 1 + VIEW_EDGE), Vector2(-VIEW_EDGE, 1 + VIEW_EDGE)]:
			view.append(here * (camera.global_position + camera.project_ray_normal(corner * size)))
	draw_rooms_from(here * camera.global_position, view)


## rooms: 1 for each to draw. Empty for all.
func _draw_rooms(rooms: PackedByteArray) -> void:
	if rooms.is_empty():
		_drawn_for = Vector3.INF
		rooms.resize(data.rooms.size())
		rooms.fill(1)
	if rooms == _drawn:
		return
	for i in _room_parts.size():
		if _drawn.is_empty() or _drawn[i] != rooms[i]:
			for g: GeometryInstance3D in _room_parts[i]:
				_draw_part(g, rooms[i] == 1)
	_drawn = rooms


## A part that is left out still casts its shadow. If a plain mesh does that for it, the part itself goes to no layer.
func _draw_part(g: GeometryInstance3D, drawn: bool) -> void:
	if g.has_node(^"Shade"):
		g.layers = INSIDE_LAYER if drawn else 0
	elif not drawn:
		g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
	else:
		g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if _aboard else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func _see(rooms: PackedByteArray) -> void:
	if rooms == _in_sight:
		return
	_in_sight = rooms
	for i in _lamps.size():
		_show_lamp(i)
	for i in _probes.size():
		_probes[i].visible = _in_sight[i] == 1
	for i: int in _small_parts:
		for g: GeometryInstance3D in _small_parts[i]:
			g.visible = _in_sight[i] == 1
	_place_shadows()


func _light(group: StringName, lit: bool) -> void:
	for i in _lamps.size():
		if data.lamps[i].group == group:
			_show_lamp(i)
			if i < MAX_LAMPS:
				_lamp_levels[i] = (Soften.DIM if group == BLINKING and Soften.on() else 1.0) if lit else 0.0
	for f in _lamp_faces:
		f.set_shader_parameter(&"levels", _lamp_levels)
		if group == ALARM:
			f.set_shader_parameter(&"dead", 1.0 if lit else 0.0)
	# a part called lamps_<group> is shown only while that group is on
	if group != BLINKING:
		for n in find_children("lamps_" + group, "Node3D", true, false):
			n.visible = lit


func _on_blink() -> void:
	_blink_lit = not _blink_lit
	_light(BLINKING, _blink_lit)
	_blink.start(BLINK_ON if _blink_lit else BLINK_OFF)


# ---------------------------------------------------------------- screens

func screen_names() -> Array[StringName]:
	return _screens.keys()


## This ship's own unlit material for a screen. Null if there is no such screen.
func screen_material(screen: StringName) -> StandardMaterial3D:
	return _screens.get(screen)


## Show a picture (a SubViewport's texture, say). Null goes back to the dim blank screen.
func set_screen_texture(screen: StringName, texture: Texture2D) -> void:
	var m := screen_material(screen)
	if m:
		m.albedo_texture = texture
		m.albedo_color = Color.WHITE if texture else _screen_dim


# ---------------------------------------------------------------- what is drawn

## Graphics settings, each 0 (low) to 3 (ultra). The hull's outline, lamps and open doors show from as far at every level.
func set_quality(shadows: int, lighting: int, detail: int) -> void:
	_shadows = clampi(shadows, 0, 3)
	_lighting = clampi(lighting, 0, 3)
	_detail = clampi(detail, 0, 3)
	set_aboard(_aboard)


func _ready() -> void:
	if ResourceLoader.exists(QUALITY):
		load(QUALITY).follow(self, _read_quality)


func _read_quality() -> void:
	var q: Variant = load(QUALITY)
	set_quality(q.level("shadows"), q.level("lighting"), q.level("detail"))


func _place_shadows() -> void:
	set_lamp_shadows(CABIN_SHADOWS[_shadows] if _aboard else 0, OUTSIDE_SHADOWS[_shadows])


## The soft light of the rooms. Without it the sky's light, which is brown beside Ondra, shines through the walls.
## One probe round all the rooms gives it at every level, and something for mirrors to show. Better levels add one for each
## room, whose reflections are right.
## Each is drawn once, so moving things are not in it.
func _place_probes() -> void:
	if _all_rooms == null and not data.rooms.is_empty():
		set_notify_transform(true)
		_stand_in = ShaderMaterial.new()
		_stand_in.shader = STAND_IN
		for r in data.rooms:
			var plain := MeshInstance3D.new()
			plain.name = "StandIn_" + String(r.name)
			plain.mesh = BoxMesh.new()
			plain.mesh.material = _stand_in
			plain.position = (r.min + r.max) * 0.5
			plain.scale = r.max - r.min
			plain.layers = STAND_IN_LAYER
			plain.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			add_child(plain)
		var all := AABB()
		for r in data.rooms:
			var box := AABB(r.min, r.max - r.min)
			all = all.merge(box) if all.has_volume() else box
		_all_rooms = _probe("Probe_all", all)
		_soften()
	var wanted := _aboard and _lighting >= PROBES_FROM
	if wanted == not _probes.is_empty():
		return
	for p in _probes:
		p.queue_free()
	_probes.clear()
	if wanted:
		for r in data.rooms:
			_probes.append(_probe("Probe_" + String(r.name), AABB(r.min, r.max - r.min)))
			if data.room_at(data.seat("pilot").get("pos", Vector3.INF)) == r.name:
				_probes[-1].ambient_color_energy = COCKPIT_SOFT * _softer()
			_probes[-1].visible = _in_sight[_probes.size() - 1] == 1
			if RenderingServer.get_current_rendering_method() == "forward_plus":      # the others light a thing with eight lamps at most
				_probes[-1].add_child(_fill(r.max - r.min))
		for p in _probes:
			p.set_meta(&"soft", p.ambient_color_energy)
		_soften()
		_looks = 0                                # each is drawn once, so with every room there
		_draw_rooms(PackedByteArray())


func _softer() -> float:
	return SOFTER.get(data.name, 1.0)


## Where a probe looks from: under the lamp nearest the middle. The middle itself is often inside a cupboard or a floor,
## and then every mirror in the room is black.
func _clear_spot(box: AABB) -> Vector3:
	var middle := box.get_center()
	var best := middle
	var far := INF
	for l in data.lamps:
		var at: Vector3 = l.pos - Vector3(0.0, 0.35, 0.0)
		if l.group != &"alarm" and box.has_point(at) and at.distance_to(middle) < far:
			best = at
			far = at.distance_to(middle)
	return best


func _probe(called: String, box: AABB) -> ReflectionProbe:
	var p := ReflectionProbe.new()
	p.name = called
	p.position = box.get_center()
	p.size = box.size + Vector3.ONE * 1.2      # walls and ceilings stand outside the box you can walk in
	p.origin_offset = _clear_spot(box) - p.position
	p.blend_distance = 0.1
	p.interior = true
	p.box_projection = true
	p.ambient_mode = ReflectionProbe.AMBIENT_COLOR
	p.ambient_color = Color(1.0, 0.96, 0.9)
	p.ambient_color_energy = ROOM_SOFT * _softer()
	p.set_meta(&"soft", p.ambient_color_energy)
	p.cull_mask = REAL_ROOMS if _still >= STILL else STAND_IN_LAYER
	p.reflection_mask = INSIDE_LAYER
	p.max_distance = 20.0
	Mirrors.keep(p)
	add_child(p)
	return p


## The soft light of a room for its own reflection, from the middle and through everything.
func _fill(room: Vector3) -> OmniLight3D:
	var l := OmniLight3D.new()
	l.name = "Fill"
	l.layers = FILL_LAYER
	l.light_cull_mask = INSIDE_LAYER
	l.light_color = Color(1.0, 0.96, 0.9)
	l.light_specular = 0.0
	l.omni_range = room.length() * 0.5 + 1.0
	l.omni_attenuation = 0.0                      # as bright at the walls as in the middle
	return l


## The camera is aboard: keep the rooms and the most detailed outside on, whatever the distance.
func set_aboard(aboard: bool) -> void:
	_aboard = aboard
	var size := maxf(data.length / 40.0, 0.01)
	var exact := _shadows == 3 and _levels.size() > 2
	for i in _levels.size():
		var from: float = 0.0 if i == 0 else LEVEL_ENDS[i - 1] * size
		var last := i == _levels.size() - 1 or i >= LEVEL_ENDS.size()
		if i == 1:
			from *= NEAR_MODEL[_detail]
		var to: float = 0.0 if last else LEVEL_ENDS[i] * size * LEVEL_OVERLAP * (NEAR_MODEL[_detail] if i == 0 else 1.0)
		_levels[i].visible = i == 0 or not aboard or i == 1 and _levels.size() > 2  # for its plain shadow
		_range(_levels[i], 0.0 if aboard else from, 0.0 if aboard else to)
		for g: GeometryInstance3D in _levels[i].find_children("*", "GeometryInstance3D", true, false):
			if g in _shades:
				continue
			if not g.has_meta(&"others"):
				g.set_meta(&"others", g.layers & ~(OUTSIDE_LAYER | OWN_HULL_LAYER | DETAIL_LAYER))       # doors are on the rooms' layer too
			g.layers = 0 if aboard and i > 0 else int(g.get_meta(&"others")) | (OWN_HULL_LAYER if aboard else DETAIL_LAYER if exact or i == 0 and _levels.size() > 1 else OUTSIDE_LAYER)
	_plain_shadows(size)
	if _rooms:
		_range(_rooms, 0.0, 0.0 if aboard else ShipFiles.INSIDE_NEAR + data.length * 0.5)
		for g: GeometryInstance3D in _rooms.find_children("*", "GeometryInstance3D", true, false):
			if g.name == &"Shade":
				g.visible = aboard
				continue
			_draw_part(g, true)
			if g.name.begins_with(SMALL) and SMALL_REACH[_detail] < INF:      # measured from the middle of the part
				g.visibility_range_end = SMALL_REACH[_detail] + g.get_aabb().size.length() * 0.5
				if g.has_node(^"Shade"):
					(g.get_node(^"Shade") as GeometryInstance3D).visibility_range_end = g.visibility_range_end
		_drawn = PackedByteArray()
		_draw_rooms(_drawn)
		if aboard != RenderingServer.frame_pre_draw.is_connected(_hide_rooms):
			if aboard:
				RenderingServer.frame_pre_draw.connect(_hide_rooms)
			else:
				RenderingServer.frame_pre_draw.disconnect(_hide_rooms)
	for g in _panes:
		g.set_instance_shader_parameter(&"clear", 1.0 if aboard else 0.0)
	_place_panels()
	_place_shadows()
	_place_probes()
	_look.autostart = _aboard                 # for when it is not in the tree yet
	if not _aboard:
		_still = 0                            # seen from outside, plain boxes will do
		_reflect(STAND_IN_LAYER)
		_look.stop()
		var all := _in_sight.duplicate()
		all.fill(1)
		_looks = 0
		_see(all)
	elif _look.is_inside_tree() and _look.is_stopped():
		_look.start()


## Shadows cost more than the ships that cast them. Near by, a place's lamps get theirs from the second level. Past
## the first level's reach, every light gets them from the last and plainest. On Ultra the Sun keeps the exact ones.
func _plain_shadows(size: float) -> void:
	if _levels.size() < 3:
		return
	var exact := _shadows == 3
	if _shades.is_empty():
		_add_shades(_levels[1], SHADE_LAYER)
		_near_shades = _shades.size()
		_add_shades(_levels[-1], OUTSIDE_LAYER)
	for i in range(1, _levels.size() - 1):
		for g: GeometryInstance3D in _levels[i].find_children("*", "GeometryInstance3D", true, false):
			if not g in _shades:
				g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF if _aboard or not exact else GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	var near: float = LEVEL_ENDS[0] * size * NEAR_MODEL[_detail]
	var fine := near if exact or _aboard else near * FINE_SHADOW
	for g: GeometryInstance3D in _levels[0].find_children("Shade*", "GeometryInstance3D", true, false):
		if g.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY:
			if not g.has_meta(&"ends"):
				g.set_meta(&"ends", g.visibility_range_end)
			var ends: float = g.get_meta(&"ends")
			g.visibility_range_end = ends if exact or _aboard else (minf(ends, fine) if ends > 0.0 else fine)
	for i in _shades.size():
		var s := _shades[i]
		s.visible = i < _near_shades or not exact and not _aboard
		s.visibility_range_begin = 0.0 if i < _near_shades else fine
		s.visibility_range_end = (0.0 if exact or _aboard else near) if i < _near_shades else LEVEL_ENDS[_levels.size() - 2] * size


func _add_shades(level: Node3D, layer: int) -> void:
	for g: MeshInstance3D in level.find_children("*", "MeshInstance3D", true, false):
		var s := MeshInstance3D.new()
		s.name = "Shade"
		s.mesh = PlaceShades.of(g.mesh) if PlaceShades.of(g.mesh) else g.mesh
		s.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
		s.layers = layer
		g.add_child(s)  # so it goes where its part goes
		_shades.append(s)


func is_aboard() -> bool:
	return _aboard


static func _range(root: Node3D, from: float, to: float) -> void:
	for g: GeometryInstance3D in root.find_children("*", "GeometryInstance3D", true, false):
		g.visibility_range_begin = from
		g.visibility_range_end = to


# ---------------------------------------------------------------- building

func _build(d: ShipData, files: ShipFiles) -> void:
	data = d
	name = d.name
	for i in files.outside.size():
		var n: Node3D = files.outside[i].instantiate()
		n.name = "Outside%d" % i
		add_child(n)
		_levels.append(n)
	if files.inside:
		_rooms = files.inside.instantiate()
		_rooms.name = "Inside"
		add_child(_rooms)
		for g: GeometryInstance3D in _rooms.find_children("*", "GeometryInstance3D", true, false):
			g.layers = INSIDE_LAYER
	_build_motions()
	_build_turrets()
	_build_engines()
	_build_lamps()
	_build_surfaces()
	_build_rooms()  # before the shadows, which are no parts of a room
	for root: Node3D in [_levels[0], _rooms]:
		if root:
			for g: MeshInstance3D in root.find_children("*", "MeshInstance3D", true, false):
				PlaceShades.use(g)
	_throttle = _level_mover(func(v: float) -> void: set_engine_level(&"main", v), 1.0)
	_lift = _level_mover(func(v: float) -> void: set_engine_level(&"lift", v), 1.0)
	_heat = _level_mover(_set_heat, INF)
	_dim = _level_mover(_set_dimmed, 1.0)
	set_aboard(false)
	set_process(false)


func _level_mover(changed: Callable, high: float) -> Mover:
	var m := Mover.new()
	m.changed = changed
	m.high = high
	return m


func _build_motions() -> void:
	var by_name: Dictionary[StringName, Array] = {}
	for root in _levels + ([_rooms] if _rooms else []):
		for n: Node3D in root.find_children("*", "Node3D", true, false):
			by_name.get_or_add(n.name, []).append(n)
	var index: Dictionary[StringName, int] = {}
	for m in data.motions:
		if not by_name.has(m.part):
			push_error("%s: '%s' should move but is in no model" % [data.name, m.part])
			continue
		if not index.has(m.part):
			var p := Part.new()
			p.nodes.assign(by_name[m.part])
			p.origin = p.nodes[0].position
			index[m.part] = _parts.size()
			_parts.append(p)
		var g: Mover = _movers.get_or_add(m.group, Mover.new())
		var k := Motion.new()
		k.mover = g
		k.turns = m.kind == "turn"
		k.axis = m.axis.normalized()
		k.amount = m.amount
		k.start = m.start
		k.per_value = 1.0 / (m.end - m.start)
		k.rest = m.rest
		if ShipData.is_signed(m):
			k.low = -1.0
			g.low = -1.0
		_parts[index[m.part]].motions.append(k)
		if not g.parts.has(index[m.part]):
			g.parts.append(index[m.part])
	if _movers.has(&"gear"):  # on the Tern the legs are a fifth of the outside
		var legs: Array[Part] = []
		var doors := false
		for i in _movers[&"gear"].parts:
			var part := String(_parts[i].nodes[0].name)
			doors = doors or part.begins_with("gear_door")
			if part.begins_with("gear") and not part.contains("door"):  # the lever in the cockpit moves with them
				legs.append(_parts[i])
		if doors:
			for p in legs:
				p.behind = _movers[&"gear"]
	for p in _parts:
		_pose(p)
	for i in 2:
		var group := [&"flap_left", &"flap_right"][i] as StringName
		_flaps[i] = _movers.get(group)
		var most := 0.0
		for m in data.motions_of(group):
			if m.kind == "turn":
				most = maxf(most, absf(m.amount))
		_flap_max[i] = most if most > 0.0 else 1.0
	var covers: Array[StringName] = [&"lift"]
	for e in data.engines_of("lift"):
		if e.bay and not covers.has(e.bay):
			covers.append(e.bay)
	for c in covers:
		if _movers.has(c):
			_covers.append(_movers[c])


## Sorts the parts of the inside by room, so those out of sight can be left out.
func _build_rooms() -> void:
	if _rooms == null or not _plan.measured or _rooms.find_children(ROOM + "*", "", true, false).is_empty():
		return
	var names := data.rooms.map(func(r: Dictionary) -> String: return r.name)
	var doors: Dictionary[StringName, StringName] = {}
	for d in data.doors:
		for m in data.motions_of(d.group):
			doors[m.part] = StringName(d.group)
	_small_parts.clear()
	_room_parts.assign(names.map(func(_n: String) -> Array: return []))
	var panes: Dictionary[StringName, AABB] = {}
	for mi: MeshInstance3D in _rooms.find_children("*", "MeshInstance3D", true, false):
		var at := Transform3D.IDENTITY
		var up: Node3D = mi
		var door := &""
		while up != self:
			at = up.transform * at
			door = doors.get(up.name, door)
			up = up.get_parent()
		var called := String(mi.name).trim_prefix(ROOM).trim_prefix(SMALL)
		if called != mi.name:
			_room_parts[names.find(called)].append(mi)
		elif door != &"":
			for i in mi.mesh.get_surface_count():
				var m := mi.mesh.surface_get_material(i)
				if m and m.resource_name in ShipFiles.GLASS:
					var box := AABB()
					for v: Vector3 in mi.mesh.surface_get_arrays(i)[Mesh.ARRAY_VERTEX]:
						box = AABB(at * v, Vector3.ZERO) if box.position == Vector3.ZERO and box.size == Vector3.ZERO else box.expand(at * v)
					panes[door] = panes[door].merge(box) if panes.has(door) else box
		else:                                     # levers, screens, fuses: with the room they stand well inside
			var room := _plan.home_of(at * mi.get_aabb())
			if room >= 0:
				_room_parts[room].append(mi)
	_plan.add_doors(data, panes)


func _build_engines() -> void:
	for e in data.engines:
		var p := EnginePoint.new()
		p.name = e.name
		p.kind = e.kind
		p.radius = e.radius
		p.thrust = e.thrust
		p.transform = _facing(e.pos, e.fires)
		add_child(p)
		_points.get_or_add(p.kind, []).append(p)
		_engine_level[p.kind] = 0.0
	_engine_levels.resize(MAX_ENGINES)


## Lamps of the cabin and its alarm are inside even where no room is written down, as in a lift shaft or high under a vaulted roof.
## Only those over the buttons of outer doors are on the hull.
func _lamp_is_inside(lamp: Dictionary) -> bool:
	return data.room_at(lamp.pos, 0.3) != "" or (lamp.group in ["cabin", "alarm"] and not String(lamp.name).ends_with("_button"))


func _build_lamps() -> void:
	_plan = ShipRooms.new(data)
	_ends = Vector2(0.0, -0.01)
	for l in data.lamps:
		_ends = Vector2(maxf(_ends.x, l.pos.z), minf(_ends.y, l.pos.z))
	_in_sight.resize(data.rooms.size())
	_in_sight.fill(1)
	_lamp_levels.resize(MAX_LAMPS)
	for i in data.lamps.size():
		var d := data.lamps[i]
		var inside := _lamp_is_inside(d)
		var l: Light3D
		if d.fires is Vector3:
			var s := SpotLight3D.new()
			s.spot_range = d.range
			s.spot_angle = 32.0
			l = s
		else:
			var o := OmniLight3D.new()
			o.omni_range = d.range
			l = o
		l.name = d.name
		l.transform = _facing(d.pos, d.fires if d.fires is Vector3 else Vector3.FORWARD)
		l.light_color = Color.html(d.color)
		l.light_energy = d.energy
		if inside:
			l.layers |= INSIDE_LAYER                # or the reflections, which see only that layer, would leave the lamp out
			_lamp_groups[StringName(d.group)] = true
		l.light_cull_mask = INSIDE_LAYER if inside else ~(INSIDE_LAYER | SHADE_LAYER) & 0xFFFFF
		l.shadow_caster_mask = l.light_cull_mask    # what a lamp does not light needs no shadow from it
		l.distance_fade_enabled = true
		var seen := ShipFiles.INSIDE_NEAR * (1.0 if d.range > NOOK else 0.5)
		l.distance_fade_begin = seen * 0.7 if inside else 200.0 + d.range
		l.distance_fade_length = seen * 0.3 if inside else 100.0
		l.distance_fade_shadow = l.distance_fade_begin * 0.5
		add_child(l)
		_lamps.append(l)
		var room := -1
		if inside and data.room_at(d.pos) == "":  # in a roof higher than the room is written down: it lights the room below
			room = _plan.room_of(d.pos - Vector3(0.0, 0.5, 0.0))
		if inside and room < 0:
			room = _plan.room_of(d.pos)
		_lamp_room.append(room)
		_lights_on[StringName(d.group)] = (inside and d.group != ALARM) or _lights_on.get(StringName(d.group), false)
	# alarm lamps are seldom on, so they neither give nor need any
	var homes := _lamp_room.duplicate()
	for i in homes.size():
		if data.lamps[i].group == ALARM:
			homes[i] = -1
	_make_up = _plan.make_up(data.lamps, homes)
	if _rooms:
		for i in data.rooms.size():
			var part := _rooms.find_child(SMALL + String(data.rooms[i].name), true, false) as GeometryInstance3D
			if part:
				_small_parts.get_or_add(i, []).append(part)
	_build_ground_shade()
	_look = Timer.new()                       # follows the camera from room to room
	_look.wait_time = 0.1
	_look.timeout.connect(_look_round)
	add_child(_look)
	if _lights_on.has(BLINKING):
		_blink = Timer.new()
		_blink.one_shot = true
		_blink.timeout.connect(_on_blink)
		add_child(_blink)
	for g in _lights_on:
		_light(g, _lights_on[g])


## The sky does not reach under a hull, and no light in Godot knows that outdoors, so a landed ship seemed to hover.
## art/ships/ground_shade.py works out the patch. It grows with the gear and is gone a few metres up.
func _build_ground_shade() -> void:
	var file := "%s/%s/ground_shade.png" % [ShipData.FOLDER, data.name]
	var where: Array = _shade_places().get(data.name, [])
	if where.is_empty() or not _movers.has(&"gear") or not ResourceLoader.exists(file):
		return
	_ground_shade = Decal.new()
	_ground_shade.name = "GroundShade"
	_ground_shade.texture_albedo = load(file)
	# It is the sky that is hidden, and its shine on wet ground. Lamps under the hull still light it.
	_ground_shade.albedo_mix = 0.35
	if _no_sky == null:
		var dot := Image.create_empty(4, 4, false, Image.FORMAT_RGB8)
		dot.fill(Color(0.0, 0.85, 0.0))
		_no_sky = ImageTexture.create_from_image(dot)
	_ground_shade.texture_orm = _no_sky
	_ground_shade.size = Vector3(where[2], SHADE_DEPTH * 2.0, where[3])
	_ground_shade.position = Vector3(where[0], data.ground + SHADE_OVER - SHADE_DEPTH, where[1])
	_ground_shade.upper_fade = 0.0001             # full at the wheels, less and less for ground further down
	_ground_shade.lower_fade = 1.0
	_ground_shade.cull_mask = VfxKit.SOLID & ~(INSIDE_LAYER | OWN_HULL_LAYER | DETAIL_LAYER)
	_ground_shade.distance_fade_enabled = true
	_ground_shade.distance_fade_begin = 150.0 + data.length * 4.0
	_ground_shade.distance_fade_length = 50.0
	add_child(_ground_shade)
	_darken_ground(_movers[&"gear"].value)


func _darken_ground(gear: float) -> void:
	if _ground_shade:
		_ground_shade.visible = gear > 0.01
		_ground_shade.modulate.a = gear * SHADE_MOST


static func _shade_places() -> Dictionary:
	if _shade_rows.is_empty():
		_shade_rows = JSON.parse_string(FileAccess.get_file_as_string(ShipData.FOLDER + "/ground_shades.json"))
	return _shade_rows


## Materials that differ from ship to ship go on this ship's own nodes.
func _build_surfaces() -> void:
	var door_groups := data.doors.map(func(x: Dictionary) -> String: return x.group)
	for m in data.motions:
		if m.group in door_groups or m.group == ROOF_DOORS:
			for n in find_children(m.part, "GeometryInstance3D", true, false):
				n.layers = n.layers | INSIDE_LAYER        # doors in the skin have an indoor face
	var tiles: Dictionary[Material, Material] = {}
	for s in data.screens:
		_screens[StringName(s.name)] = _blank_screen()
	for mi: MeshInstance3D in find_children("*", "MeshInstance3D", true, false):
		if mi.name == WICK_ROD:
			_wick = StandardMaterial3D.new()
			_wick.roughness = 0.15
			_wick.emission_enabled = true
			_wick.emission = WICK_LIT
			mi.material_override = _wick
			set_wick(0.0)
			continue
		for i in mi.mesh.get_surface_count():
			var m := mi.mesh.surface_get_material(i)
			if m == null:
				continue
			if m.resource_name == ShipFiles.SUIT:
				mi.set_surface_override_material(i, WORN_SUIT)
			elif m.resource_name in ShipFiles.GLASS:
				if m is ShaderMaterial:
					_panes.append(mi)
			elif m.resource_name == "throat":
				mi.set_surface_override_material(i, _throat(m, _home(mi)))
			elif m.resource_name.begins_with("light") and not _in_strips(mi):
				mi.set_surface_override_material(i, _lamp_face(m, _home(mi)))
			elif m.resource_name in HEATED or (m.resource_name == "paint" and m.emission_texture != null):
				if not tiles.has(m):
					tiles[m] = m.duplicate()
					tiles[m].emission_enabled = true
					if m.emission_texture:                 # painted tiles come with a map of where they glow
						tiles[m].emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
					tiles[m].emission_energy_multiplier = 0.0
					_tiles.append(tiles[m])
				mi.set_surface_override_material(i, tiles[m])
			elif m.resource_name == "screen":
				for s in data.screens:
					if s.part == mi.name:
						mi.set_surface_override_material(i, _screens[StringName(s.name)])


func _throat(m: BaseMaterial3D, home: Vector3) -> ShaderMaterial:
	var out := ShaderMaterial.new()
	out.shader = THROAT_SHADER
	var mouths := PackedVector4Array()
	var fires := PackedVector4Array()
	for e in data.engines.slice(0, MAX_ENGINES):
		var p: Vector3 = e.pos - home
		mouths.append(Vector4(p.x, p.y, p.z, e.radius))
		# Lift engines and thrusters are clusters of nozzles round one mark; a main engine is one bell.
		fires.append(Vector4(e.fires.x, e.fires.y, e.fires.z, 1.05 if e.kind == "main" else 5.0))
	out.set_shader_parameter(&"base", m.albedo_color)
	out.set_shader_parameter(&"count", mouths.size())
	out.set_shader_parameter(&"mouths", mouths)
	out.set_shader_parameter(&"fires", fires)
	out.set_shader_parameter(&"levels", _engine_levels)
	_throats.append(out)
	return out


## Red strips are shown in an alarm and hidden otherwise, so they need no lamp to follow.
func _in_strips(n: Node) -> bool:
	while n != self and n != null:
		if n.name == &"lamps_alarm":
			return true
		n = n.get_parent()
	return false


func _lamp_face(m: BaseMaterial3D, home: Vector3) -> ShaderMaterial:
	var out := ShaderMaterial.new()
	out.shader = LAMP_SHADER
	var at := PackedVector3Array()
	for l in data.lamps.slice(0, MAX_LAMPS):
		at.append(l.pos - home if l.group != ALARM else Vector3.ONE * 1e6)      # no white face belongs to a red lamp
	out.set_shader_parameter(&"base", m.albedo_color)
	out.set_shader_parameter(&"glow", m.emission)
	out.set_shader_parameter(&"power", m.emission_energy_multiplier)
	out.set_shader_parameter(&"count", at.size())
	out.set_shader_parameter(&"lamps", at)
	out.set_shader_parameter(&"levels", _lamp_levels)
	out.set_shader_parameter(&"home", home)
	out.set_shader_parameter(&"ends", _ends)
	_lamp_faces.append(out)
	return out


func _blank_screen() -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	m.albedo_color = _screen_dim
	return m


## Where a part's own origin was modelled, in ship coordinates. Parts are drawn unturned.
func _home(n: Node3D) -> Vector3:
	var at := Vector3.ZERO
	while n != self:
		var p := _part_of(n)
		at += p.origin if p else n.position
		n = n.get_parent()
	return at


func _part_of(n: Node3D) -> Part:
	for p in _parts:
		if n in p.nodes:
			return p
	return null


static func _facing(at: Vector3, way: Vector3) -> Transform3D:
	return Transform3D(Basis.looking_at(way, Vector3.UP if absf(way.normalized().y) < 0.99 else Vector3.FORWARD), at)
