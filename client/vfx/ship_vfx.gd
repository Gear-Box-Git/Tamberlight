class_name ShipVfx
extends Node3D
## All flight effects of one ship. Add as a child of the ship model with no offset, call
## setup(model) once, then update(state, delta) once a frame. Everything is hidden when idle.
##
## State keys, all optional: mode (0 work, 1 travel, 2 air, or the tl-core name), throttle, lift, gear, panels, flaps,
## skin_temp (K), air_density (kg/m3), height (m, model origin above ground), speed (m/s),
## velocity (ship axes), rcs_translate, rcs_rotate (right-hand turns about ship axes),
## ground_colour, dusty (0-1), up (world up, for round planets), wind (world, m/s), daylight (0-1). gear and flaps change nothing here:
## flaps catch the entry glow by themselves because it follows the hull surface.
##
## Engines come from the ship's EnginePoint marks. A bare model is read by name instead: engine_* (exhaust along the node's +Z), engine_lift* (along its -Y), rcs_* (along
## its +Z, or outward from the hull if the node is not turned). A mesh node is read by its bounds, so
## its origin can be anywhere. Draw calls: 8, plus the open heat panels drawn once more while hot.

const TERN_AABB := AABB(Vector3(-11.5, -3.0, -20), Vector3(23, 8.2, 40))
const TERN_MAIN: Array[Vector3] = [Vector3(-1.05, 1.0, 20), Vector3(1.05, 1.0, 20), Vector3(-1.05, -1.0, 20), Vector3(1.05, -1.0, 20)]
const TERN_LIFT: Array[Vector3] = [Vector3(-3.6, -2.6, -9), Vector3(3.6, -2.6, -9), Vector3(-4.2, -2.6, 9), Vector3(4.2, -2.6, 9)]
## Height of a Tern above which its lift engines raise no dust. Everything about dust grows with `reach`.
const DUST_CEILING := 40.0
## As in shaders/plume.gdshader: how far up its bell a flame begins, in nozzle radii.
const IN_BELL := 1.2
## Everything but the rooms of the ship the camera is in, which engine light would reach through the hull.
const LIT := 0xFFFFF & ~ShipModel.INSIDE_LAYER
## Hull heat, K, from which air over the hull shimmers.
const HAZE_FROM := 420.0
const HAZE_FULL := 900.0
## Dust that falls this far behind a ship starts again under it.
const LEFT_BEHIND := 400.0
## Everything indexed by quality: 0 low, 1 medium, 2 high, 3 ultra.
## Dust must hide the same amount at every level, or players would choose Low to see through it.
## So fewer billows are made larger, and billow_density() makes up the rest.
const BILLOWS := [230, 340, 620, 900]
const BILLOW_SIZE := [1.3, 1.14, 1.0, 0.9]
## Few billows leave more gaps between them than many of the same thickness. Measured with lab/cover.tscn.
const BILLOW_EXTRA := [1.25, 1.1, 1.0, 1.0]
const SPARKS := [60, 130, 240, 360]
const STREAKS := [50, 100, 160, 220]
const PLUME_STEPS := [12, 18, 26, 40]
const PLASMA_STEPS := [22, 34, 48, 72]

## 0 low, 1 medium, 2 high, 3 ultra. Low turns heat shimmer off; ultra lets engine light cast shadows.
@export_range(0, 3) var quality := 2:
	set(v):
		quality = clampi(v, 0, 3)
		if _ready_done:
			_apply_quality()

## Each engine: pos, dir (both ship axes), radius, kind (0 main, 1 lift, 2 thruster), node, power.
var engines: Array[Dictionary] = []
var panels: Array[MeshInstance3D] = []
var hull_aabb := TERN_AABB
## The caller stopped calling update() because nothing showed. The next call starts from what is round the ship then.
var resting := false
## How thick the haze is on the way to the camera, per metre.
var haze := 0.0:
	set(v):
		if absf(v - haze) > haze * 0.02:
			haze = v
			for n in _seen_by_camera:
				_param(n, "haze", v)
var used_fallback := false

var plumes: MultiMeshInstance3D
var shimmer: MultiMeshInstance3D
var entry_skin: MeshInstance3D
var entry_plasma: MeshInstance3D
var sparks: GPUParticles3D
var streaks: GPUParticles3D
var dust: GPUParticles3D
var dust_sheet: MeshInstance3D
var main_light: OmniLight3D
var lift_light: OmniLight3D
## World-space parent of the dust. Moved only by shift_origin() while dust is in the air.
var anchor: Node3D

## Current strengths after smoothing, 0-1.
var throttle := 0.0
var lift := 0.0
var air := 0.0
var entry := 0.0
var dust_amount := 0.0
var panel_heat := 0.0
var _shown_heat := -1.0
## Size of the lift engines beside a Tern's. A small ship raises a small cloud.
var reach := 1.0

var _fresh := true
var _stand := 0.0  ## Height of the ship's middle when it stands on its gear.
var _shut: Array[StringName] = []
var _seen_by_camera: Array[GeometryInstance3D] = []
var _ready_done := false
var _model: Node3D
var _marked := false
var _temp := 280.0
var _head := Vector3.FORWARD
var _travel := 0.0
var _streak := 0.0
var _plasma := 0.0
var _flow := 0.0
var _dust_left := 0.0
var _spark_left := 0.0
var _colour := Color(0.659, 0.443, 0.310)
var _panel_mats: Array[ShaderMaterial] = []


func setup(model: Node3D) -> void:
	_clear()
	_model = model
	_from_points(model)
	_marked = not engines.is_empty()
	_find(model, Transform3D.IDENTITY)
	if model is ShipModel:
		panels.clear() # hatches and wingtips are called panels too, so go by what unfolds with the heat panels
		_heat_panels(model)
	hull_aabb = _bounds(model, Transform3D.IDENTITY, AABB(), true)
	if hull_aabb.size.length() < 1.0:
		hull_aabb = TERN_AABB
	used_fallback = engines.filter(func(e: Dictionary) -> bool: return e.kind < 2).is_empty()
	if used_fallback:
		for p in TERN_MAIN:
			_add_engine(p, Vector3.BACK, 0.8, 0, null)
	if engines.filter(func(e: Dictionary) -> bool: return e.kind == 1).is_empty() and (used_fallback or _tern_sized()):
		for p in TERN_LIFT:
			_add_engine(p, Vector3.DOWN, 0.5, 1, null)
	if engines.filter(func(e: Dictionary) -> bool: return e.kind == 2).is_empty():
		_default_thrusters()
	_measure()
	_build()
	_ready_done = true
	_fresh = true
	_apply_quality()
	update({}, 0.0)


func model() -> Node3D:
	return _model


## Whether a ship in this state has anything to show, however faint. Cheap, so that parked ships cost nothing.
static func shows(state: Dictionary) -> bool:
	return state.get("throttle", 0.0) > 0.0 or state.get("lift", 0.0) > 0.0 or state.get("panels", 0.0) > 0.0 \
			or state.get("skin_temp", 0.0) > HAZE_FROM \
			or state.get("speed", 0.0) > 60.0 and state.get("air_density", 0.0) > 0.0


## Call when the client moves its world origin: pass what was added to every world position.
func shift_origin(offset: Vector3) -> void:
	if anchor and anchor.is_inside_tree():
		anchor.global_position += offset


## Call when the world is drawn from another place altogether, so that no dust hangs in the sky there.
func forget_dust() -> void:
	if _ready_done:
		dust_amount = 0.0
		_dust_left = 0.0
		dust.emitting = false
		dust.visible = false
		dust_sheet.visible = false


## The ship is gone. Its flames go with it; dust it raised is left to settle. Free this once is_idle().
func let_go() -> void:
	throttle = 0.0
	lift = 0.0
	entry = 0.0
	panel_heat = 0.0
	_streak = 0.0
	_temp = 280.0
	_spark_left = 0.0
	engines.clear()
	_shut.clear()
	panels.clear()
	_model = null
	update({}, 0.0)


## Where the hull would touch something that lies this way. Both in ship axes.
func touching(way: Vector3) -> Vector3:
	var half := hull_aabb.size * 0.5
	# An ellipsoid rather than a box, whose corners are far from any hull.
	return hull_aabb.get_center() + half * (way * half).normalized()


## Draws nothing inside these rooms: `count` boxes in the axes of `into`, which leads from the world to their ship.
func keep_out_of(count: int, into: Transform3D, low: PackedVector3Array, high: PackedVector3Array) -> void:
	for n in _seen_by_camera:
		if n.is_visible_in_tree() or count == 0:
			VfxKit.keep_out_of(n.material_override, count, into, low, high)
	VfxKit.over_glass(dust.material_override, count == 0)


func update(state: Dictionary, delta: float) -> void:
	if not _ready_done:
		return
	delta = clampf(delta, 0.0, 0.1)
	if _fresh and not state.is_empty():
		# It may come into view with its engines already burning.
		_fresh = false
		delta = 60.0
	var settle := delta
	if resting:
		resting = false
		settle = 60.0
	var rho := maxf(float(state.get("air_density", 0.0)), 0.0)
	var vel: Vector3 = state.get("velocity", Vector3.ZERO)
	var speed := float(state.get("speed", vel.length()))
	var mode: Variant = state.get("mode", 0)
	throttle = VfxKit.approach(throttle, clampf(float(state.get("throttle", 0.0)), 0, 1), 0.14, delta)
	lift = VfxKit.approach(lift, clampf(float(state.get("lift", 0.0)), 0, 1), 0.14, delta)
	air = VfxKit.approach(air, 1.0 - exp(-rho / 0.2), 0.5, settle)
	_travel = VfxKit.approach(_travel, 1.0 if str(mode) in ["1", "Travel"] else 0.0, 0.8, delta)
	_temp = VfxKit.approach(_temp, float(state.get("skin_temp", 280.0)), 0.6, settle)
	# Panels only shed heat that the engines make, most of it in a long burn. They take longer to cool than to heat up.
	var hot := clampf(float(state.get("panels", 0.0)), 0, 1) * maxf(_travel, throttle * 0.6)
	panel_heat = VfxKit.approach(panel_heat, hot, 1.6 if hot > panel_heat else 5.0, delta)
	_colour = _colour.lerp(state.get("ground_colour", Color(0.659, 0.443, 0.310)), 1.0 - exp(-settle / 0.5))
	if vel.length_squared() > 1.0:
		var to := vel.normalized()
		# Halfway between opposite directions there is nothing to normalise, so jump.
		_head = to if _head.dot(to) < -0.9 else _head.lerp(to, 1.0 - exp(-settle / 0.25)).normalized()
	_update_plumes(state, delta)
	_update_entry(rho, speed, delta)
	_update_streaks(rho, speed, float(state.get("daylight", 1.0)), delta)
	_update_dust(state, rho, delta)
	_update_panels()


## True when nothing is drawn.
func is_idle() -> bool:
	for n: Node3D in [plumes, shimmer, entry_skin, entry_plasma, sparks, streaks, dust, dust_sheet, main_light, lift_light]:
		if n.visible:
			return false
	return panel_heat <= 0.002


func particle_budget() -> int:
	return dust.amount + sparks.amount + streaks.amount


# --- finding parts ---------------------------------------------------------

## Finished ships carry EnginePoint marks, which know what each engine is: -Z along the flame, with
## `kind` and `radius`. Names are only read when there are none.
func _from_points(node: Node) -> void:
	for c in node.get_children():
		if c is Marker3D and "kind" in c and "radius" in c:
			var x := _rel(c)
			_add_engine(x.origin, -x.basis.z.normalized(), c.radius, {&"main": 0, &"lift": 1}.get(c.kind, 2), c)
		elif c != self:
			_from_points(c)


func _find(node: Node, xf: Transform3D) -> void:
	for c in node.get_children():
		if c == self or not c is Node3D:
			continue
		var x: Transform3D = xf * (c as Node3D).transform
		var n := String(c.name).to_lower()
		if c is Marker3D and "kind" in c:
			continue
		elif _marked:
			if n.begins_with("panel_"):
				_collect_panels(c)
			_find(c, x)
		elif n.begins_with("engine_lift"):
			_engine_from(c, x, Vector3.DOWN, 1)
		elif n.begins_with("engine_"):
			_engine_from(c, x, Vector3.BACK, 0)
		elif n.begins_with("rcs_"):
			_engine_from(c, x, Vector3.ZERO, 2)
		else:
			if n.begins_with("panel_"):
				_collect_panels(c)
			_find(c, x)


func _collect_panels(node: Node) -> void:
	if node is MeshInstance3D and node.mesh and not panels.has(node):
		panels.append(node)
	for c in node.get_children():
		_collect_panels(c)


func _heat_panels(node: Node) -> void:
	for m: Dictionary in (_model as ShipModel).data.motions_of("panels"):
		for c in node.find_children(m.part, "MeshInstance3D", true, false):
			if c.mesh and not panels.has(c):
				panels.append(c)


func _engine_from(node: Node3D, x: Transform3D, want: Vector3, kind: int) -> void:
	var radius: float = [0.8, 0.5, 0.11][kind]
	var pos := x.origin
	var box := _bounds(node, Transform3D.IDENTITY, AABB(), true)
	if node is MeshInstance3D and node.mesh:
		box = node.mesh.get_aabb() if box.size == Vector3.ZERO else box.merge(node.mesh.get_aabb())
	var dir := _exhaust(x.basis, want, kind, pos)
	if box.size.length() > 0.05:
		var b := x * box
		var c := b.get_center()
		# Centre of the face the gas leaves by.
		pos = c + dir * (b.size * 0.5).dot(dir.abs())
		var side := b.size * (Vector3.ONE - dir.abs())
		var across := [side.x, side.y, side.z]
		across.sort()
		radius = clampf(across[1] * 0.5 * 0.92, 0.05, 6.0)
	_add_engine(pos, dir, radius, kind, node)


## A swivelled nozzle keeps its own axis. A node that carries some unrelated axis change does not.
func _exhaust(b: Basis, want: Vector3, kind: int, pos: Vector3) -> Vector3:
	b = b.orthonormalized()
	if kind == 2:
		if b.is_equal_approx(Basis.IDENTITY):
			var out := Vector3(pos.x, pos.y, 0)
			return Vector3(signf(pos.x), 0, 0) if absf(out.x) >= absf(out.y) and out.x != 0.0 else Vector3(0, -1.0 if pos.y < 0 else 1.0, 0)
		return b.z
	var own := b.z if kind == 0 else -b.y
	return own if own.dot(want) > 0.5 or kind == 1 and own.dot(want) > -0.05 else want


func _add_engine(pos: Vector3, dir: Vector3, radius: float, kind: int, node: Node3D) -> void:
	var e := {"pos": pos, "dir": dir, "radius": radius, "kind": kind, "node": node, "power": 0.0, "rest": Transform3D.IDENTITY}
	if node:
		e.rest = _rel(node).affine_inverse()
	engines.append(e)


## Transform of a node in model axes, without needing the scene tree.
func _rel(node: Node3D) -> Transform3D:
	var x := Transform3D.IDENTITY
	var n: Node = node
	while n and n != _model:
		if n is Node3D:
			x = (n as Node3D).transform * x
		n = n.get_parent()
	return x


func _bounds(node: Node, xf: Transform3D, box: AABB, first: bool) -> AABB:
	for c in node.get_children():
		if c == self or not c is Node3D or String(c.name).begins_with("col_"):
			continue
		var x: Transform3D = xf * (c as Node3D).transform
		if c is MeshInstance3D and c.mesh:
			var b: AABB = x * c.mesh.get_aabb()
			box = b if first and box.size == Vector3.ZERO else box.merge(b)
		box = _bounds(c, x, box, box.size == Vector3.ZERO)
	return box


func _tern_sized() -> bool:
	return absf(hull_aabb.size.z - 40.0) < 5.0


func _default_thrusters() -> void:
	var c := hull_aabb.get_center()
	var h := hull_aabb.size * 0.5
	var w := minf(h.x, 2.8)
	var t := minf(h.y, 2.8)
	for z: float in [c.z - h.z * 0.80, c.z + h.z * 0.78]:
		for s: float in [-1.0, 1.0]:
			_add_engine(Vector3(c.x + s * w, c.y, z), Vector3(s, 0, 0), 0.11, 2, null)
			_add_engine(Vector3(c.x + s * w * 0.6, c.y + t, z), Vector3.UP, 0.11, 2, null)
			_add_engine(Vector3(c.x + s * w * 0.6, c.y - t, z), Vector3.DOWN, 0.11, 2, null)
	for s: float in [-1.0, 1.0]:
		_add_engine(Vector3(c.x + s * w, c.y, c.z - h.z * 0.78), Vector3.FORWARD, 0.11, 2, null)
		_add_engine(Vector3(c.x + s * w, c.y, c.z + h.z * 0.80), Vector3.BACK, 0.11, 2, null)


# --- building --------------------------------------------------------------

func _clear() -> void:
	_shown_heat = -1.0
	for m in panels:
		if is_instance_valid(m):
			m.material_overlay = null
	for c in get_children():
		remove_child(c)
		c.queue_free()
	engines.clear()
	panels.clear()
	_panel_mats.clear()
	_ready_done = false
	# A ship may be fitted again with its engines running, and its new dust and sparks have yet to start.
	_dust_left = 0.0
	_spark_left = 0.0
	dust_amount = 0.0
	entry = 0.0
	_plasma = 0.0
	_streak = 0.0
	haze = 0.0


## How big the lift engines are, and which hatches stand in front of them.
func _measure() -> void:
	var area := 0.0
	var lifts := engines.filter(func(e: Dictionary) -> bool: return e.kind == 1)
	for e: Dictionary in lifts if not lifts.is_empty() else engines.filter(func(e: Dictionary) -> bool: return e.kind == 0):
		area += e.radius * e.radius
	reach = clampf(sqrt(area), 0.3, 4.0) if area > 0.0 else 1.0
	_stand = -_model.data.ground if _model is ShipModel else -hull_aabb.position.y
	_shut.clear()
	if _model is ShipModel:
		for d in _model.data.engines_of("lift"):
			var bay := StringName(d.bay) if d.bay else &"lift"
			if _model.has_group(bay) and not _shut.has(bay):
				_shut.append(bay)


func _multi(count: int, mat: ShaderMaterial) -> MultiMeshInstance3D:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_custom_data = true
	mm.mesh = VfxKit.plume_box()
	mm.instance_count = count
	mm.visible_instance_count = 0
	var i := MultiMeshInstance3D.new()
	i.layers = VfxKit.AIR_LAYER
	i.multimesh = mm
	i.material_override = mat
	i.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	i.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	# As far as the longest flame reaches, and it widens.
	i.custom_aabb = hull_aabb.grow(24.0 * engines.reduce(func(most: float, e: Dictionary) -> float: return maxf(most, e.radius), 1.0))
	return i


func _build() -> void:
	var n3 := VfxKit.noise3()
	var n2 := VfxKit.noise2()
	plumes = _multi(engines.size(), VfxKit.material("plume", {"noise3": n3}))
	shimmer = _multi(3, VfxKit.material("shimmer", {"noise3": n3}))
	(shimmer.material_override as ShaderMaterial).render_priority = -3

	var box := BoxMesh.new()
	box.size = hull_aabb.size + Vector3.ONE
	var half := hull_aabb.size * 0.5
	entry_skin = VfxKit.volume(box, VfxKit.material("entry_skin", {"noise3": n3, "half_size": box.size * 0.5}))
	entry_skin.position = hull_aabb.get_center()
	(entry_skin.material_override as ShaderMaterial).render_priority = -2
	var unit := BoxMesh.new()
	entry_plasma = VfxKit.volume(unit, VfxKit.material("entry_plasma", {"noise3": n3, "hull": _hull_axes()}))
	entry_plasma.custom_aabb = AABB(Vector3.ONE * -0.6, Vector3.ONE * 1.2)

	var wide := hull_aabb.grow(70.0)
	sparks = VfxKit.particles(SPARKS[2], 0.8, VfxKit.material("p_stream", {"wrap": false, "box": _hull_axes(), "line_length": 2.6}),
			VfxKit.material("streak", {"width": 0.045, "hot_kelvin": 1900.0, "gain": 1.6}), VfxKit.quad(Vector2(1, 1)), wide)
	sparks.position = hull_aabb.get_center()
	streaks = VfxKit.particles(STREAKS[2], 6.0, VfxKit.material("p_stream", {"wrap": true, "box": half + Vector3(9, 8, 25)}),
			VfxKit.material("streak", {"width": 0.05}), VfxKit.quad(Vector2(1, 1)), wide)
	streaks.explosiveness = 0.9
	streaks.position = hull_aabb.get_center()

	var mid := Vector3.ZERO
	var mains := engines.filter(func(e: Dictionary) -> bool: return e.kind == 0)
	for e: Dictionary in mains:
		mid += e.pos + e.dir * e.radius * 3.0
	var wide_open := sqrt(mains.reduce(func(sum: float, e: Dictionary) -> float: return sum + e.radius * e.radius, 0.0))
	main_light = _light(26.0 * clampf(wide_open / 1.8, 0.4, 5.0))
	lift_light = _light(20.0 * clampf(reach, 0.4, 5.0))
	main_light.position = mid / maxf(mains.size(), 1)

	anchor = Node3D.new()
	anchor.name = "GroundAnchor"
	anchor.top_level = true
	dust = VfxKit.particles(BILLOWS[2], 4.2, VfxKit.material("p_billow"),
			VfxKit.material("puff", {"noise2": n2, "density": 0.4, "soft": 2.0}), VfxKit.quad(), AABB(Vector3(-140, -10, -140), Vector3(280, 70, 280)))
	var plane := PlaneMesh.new()
	plane.size = Vector2(2, 2)
	dust_sheet = VfxKit.volume(plane, VfxKit.material("dust_sheet", {"noise2": n2}))
	(dust_sheet.material_override as ShaderMaterial).render_priority = -1
	VfxKit.over_glass(dust.material_override, true)
	anchor.add_child(dust)
	anchor.add_child(dust_sheet)

	for n: Node3D in [plumes, shimmer, entry_skin, entry_plasma, sparks, streaks, main_light, lift_light]:
		n.visible = false
		add_child(n)
	add_child(anchor)
	for p: GPUParticles3D in [sparks, streaks, dust]:
		p.emitting = false
	dust.visible = false
	dust_sheet.visible = false
	_seen_by_camera = [plumes, shimmer, entry_skin, entry_plasma, sparks, streaks, dust, dust_sheet]
	_build_panels(n3)


func _light(reach: float) -> OmniLight3D:
	var l := OmniLight3D.new()
	l.omni_range = reach
	l.shadow_enabled = false
	l.light_cull_mask = LIT
	l.light_specular = 0.3
	l.distance_fade_enabled = true  # only for its shadow, which a ship on the move draws anew every frame
	l.distance_fade_begin = 5000.0
	l.distance_fade_shadow = 120.0
	l.distance_fade_length = 40.0
	return l


func _hull_axes() -> Vector3:
	var h := hull_aabb.size * 0.5
	return Vector3(minf(h.x, maxf(h.x * 0.5, 2.5)), h.y * 0.85, h.z * 1.01)


func _build_panels(n3: Texture3D) -> void:
	var made := {} # the same panel at each distance shares one
	for m in panels:
		if not made.has(m.name):
			made[m.name] = _panel_material(m, n3)
		_panel_mats.append(made[m.name])


## Glow for the side of a panel that lies inwards when it is shut, which is where its fins are.
func _panel_material(panel: MeshInstance3D, n3: Texture3D) -> ShaderMaterial:
	var box := panel.mesh.get_aabb()
	var inner := Vector3.ZERO
	if _model is ShipModel:
		for m: Dictionary in _model.data.motions_of("panels"):
			if m.part == panel.name and m.kind == "turn":
				# It sets off outwards, square to itself.
				inner = -(m.axis * signf(m.amount)).cross(box.get_center()).normalized()
	var away := inner.abs()
	var flat := box.size * (Vector3.ONE - away)
	var across := Vector3.RIGHT if flat.x >= flat.z and flat.x >= flat.y else (Vector3.BACK if flat.z >= flat.y else Vector3.UP)
	var ends: Array[float] = []
	for k in 8:
		ends.append(box.get_endpoint(k).dot(inner))
	return VfxKit.material("panel_glow", {"noise3": n3, "across": across, "low": box.position, "size": box.size,
			"inner": inner, "deep": Vector2(ends.min(), ends.max())})


func _apply_quality() -> void:
	for p: Array in [[dust, BILLOWS], [sparks, SPARKS], [streaks, STREAKS]]:
		# Setting it starts the cloud afresh, even to the same number.
		if p[0].amount != p[1][quality]:
			p[0].amount = p[1][quality]
	_param(plumes, "steps", PLUME_STEPS[quality])
	_param(entry_plasma, "steps", PLASMA_STEPS[quality])
	for l: Light3D in [main_light, lift_light]:
		if l.shadow_enabled != (quality == 3):  # saying the same again makes Godot draw the shadow anew
			l.shadow_enabled = quality == 3


func _param(node: GeometryInstance3D, key: String, value: Variant) -> void:
	(node.material_override as ShaderMaterial).set_shader_parameter(key, value)


# --- per frame -------------------------------------------------------------

func _update_plumes(state: Dictionary, delta: float) -> void:
	var push: Vector3 = state.get("rcs_translate", Vector3.ZERO)
	var turn: Vector3 = state.get("rcs_rotate", Vector3.ZERO)
	var mm := plumes.multimesh
	var n := 0
	var centre := hull_aabb.get_center()
	var heat := [AABB(), AABB()]
	# No flame through a hatch that is still shut.
	var open := 1.0
	for hatch in _shut:
		open = minf(open, _model.group_value(hatch))
	var lifting := lift * smoothstep(0.4, 0.9, open)
	var steering := push != Vector3.ZERO or turn != Vector3.ZERO
	for e in engines:
		if e.kind == 2 and e.power == 0.0 and not steering:
			continue
		var pos: Vector3 = e.pos
		var dir: Vector3 = e.dir
		if e.kind == 2:
			# Gas goes one way, the ship the other.
			var arm := (pos - centre).cross(-dir)
			var want := maxf(push.dot(-dir), 0.0) + (maxf(turn.dot(arm.normalized()), 0.0) if arm.length() > 1.5 else 0.0)
			want = clampf(want, 0, 1) if want > 0.05 else 0.0
			e.power = VfxKit.approach(e.power, want, 0.03 if want > e.power else 0.09, delta)
		else:
			e.power = throttle if e.kind == 0 else lifting
		if e.power <= 0.002:
			continue
		if e.node and is_instance_valid(e.node):
			var moved: Transform3D = _rel(e.node) * e.rest
			pos = moved * pos
			dir = (moved.basis * dir).normalized()
		var p: float = e.power
		var r: float = e.radius
		var length: float
		var width: float
		var power: float
		if e.kind == 2:
			length = 15.0 * (0.6 + 0.4 * p)
			width = 5.0
			power = p * 0.8
		else:
			length = lerpf(18.0 * (0.35 + 0.65 * p) * (1.0 + 0.25 * _travel), 15.0 * (0.40 + 0.60 * p), air)
			if e.kind == 1:
				length *= 0.75
			width = lerpf(3.2, 2.6, air)
			power = smoothstep(0.0, 0.12, p) * (0.40 + 0.60 * p)
			var g: int = e.kind
			var tip := AABB(pos, Vector3.ZERO).expand(pos + dir * length * r * 1.25).grow(r * 1.6)
			heat[g] = tip if heat[g].size == Vector3.ZERO else heat[g].merge(tip)
			pos -= dir * r * IN_BELL
			length += IN_BELL
		mm.set_instance_transform(n, Transform3D(_facing(dir).scaled_local(Vector3(width * r, width * r, length * r)), pos))
		mm.set_instance_custom_data(n, Color(power, width, length, 1.0 if e.kind == 2 else 0.0))
		n += 1
	mm.visible_instance_count = n
	plumes.visible = n > 0
	if n > 0:
		_param(plumes, "air", air)
		_param(plumes, "flutter", 0.0 if Soften.on() else 0.05)

	var sh := shimmer.multimesh
	var k := 0
	if quality > 0 and air > 0.05:
		for g in 2:
			var b: AABB = heat[g]
			if b.size == Vector3.ZERO:
				continue
			var c := b.get_center()
			if g == 0:
				sh.set_instance_transform(k, Transform3D(Basis.from_scale(Vector3(b.size.x * 0.5, b.size.y * 0.5, b.size.z)), Vector3(c.x, c.y, b.position.z)))
			else:
				sh.set_instance_transform(k, Transform3D(_facing(Vector3.DOWN).scaled_local(Vector3(b.size.x * 0.5, b.size.z * 0.5, b.size.y)), Vector3(c.x, b.end.y, c.z)))
			sh.set_instance_custom_data(k, Color(air * (throttle if g == 0 else lift * 0.7), 0, 0, 0))
			k += 1
	# A hull still hot from entry heats the air above it.
	var haze := smoothstep(HAZE_FROM, HAZE_FULL, _temp) * air * (1.0 - smoothstep(40.0, 150.0, float(state.get("speed", 0.0))))
	if quality > 0 and haze > 0.02:
		var half := hull_aabb.size * 0.5
		var top := hull_aabb.get_center() + Vector3(0, half.y * 0.2, 0)
		sh.set_instance_transform(k, Transform3D(Basis(Vector3(minf(half.x, 5.0), 0, 0), Vector3(0, 0, half.z), Vector3(0, half.y + 4.0, 0)), top))
		sh.set_instance_custom_data(k, Color(haze * 0.6, 0, 0, 0))
		k += 1
	sh.visible_instance_count = k
	shimmer.visible = k > 0

	var tint := Color(0.80, 0.82, 1.0).lerp(Color(1.0, 0.66, 0.38), air)
	main_light.visible = throttle > 0.01
	main_light.light_color = tint
	main_light.light_energy = throttle * lerpf(2.2, 5.0, air)
	lift_light.visible = lifting > 0.01
	lift_light.light_color = tint
	lift_light.light_energy = lifting * lerpf(1.6, 6.0, air)
	# Near the ground it stays above it, or the ground would go dark as the ship sets down.
	var belly := hull_aabb.position.y - 1.5
	lift_light.position = Vector3(hull_aabb.get_center().x, maxf(belly, 0.8 - float(state.get("height", 1.0e6))), hull_aabb.get_center().z)


## Basis whose +Z is dir.
static func _facing(dir: Vector3) -> Basis:
	var up := Vector3.UP if absf(dir.y) < 0.9 else Vector3.RIGHT
	return Basis.looking_at(-dir, up)


func _update_entry(rho: float, speed: float, delta: float) -> void:
	# Entry happens in very thin air, so the test for air is on a log scale: none at 1e-7, full at 1e-5.
	var gas := clampf((log(maxf(rho, 1e-9)) / log(10.0) + 7.0) / 2.0, 0.0, 1.0)
	entry = 0.0 if gas <= 0.0 else VfxKit.approach(entry, gas * smoothstep(850.0, 950.0, _temp), 0.3, delta)
	_plasma = VfxKit.approach(_plasma, entry * smoothstep(400.0, 1500.0, speed) * smoothstep(950.0, 1500.0, _temp), 0.3, delta) if entry > 0.0 else 0.0
	entry_skin.visible = entry > 0.002
	entry_plasma.visible = _plasma > 0.002
	if entry_skin.visible:
		_param(entry_skin, "heading", _head)
		_param(entry_skin, "kelvin", _temp)
		_param(entry_skin, "amount", entry)
	if entry_plasma.visible:
		var axes := _hull_axes()
		var tail := lerpf(14.0, 38.0, _plasma)
		var b := _facing(-_head)
		# Hull extent as seen from each box axis.
		var reach := Vector3((axes * b.x).length(), (axes * b.y).length(), (axes * b.z).length())
		var size := Vector3(reach.x * 2 + 9, reach.y * 2 + 9, reach.z * 2 + tail * 1.5 + 4)
		var at := -_head * (tail * 1.5 - 4.0) * 0.5
		entry_plasma.transform = Transform3D(b.scaled_local(size), hull_aabb.get_center() + at)
		_param(entry_plasma, "box_to_ship", b.scaled_local(size))
		_param(entry_plasma, "box_offset", at)
		_param(entry_plasma, "heading", _head)
		_param(entry_plasma, "kelvin", _temp)
		_param(entry_plasma, "amount", _plasma)
		_param(entry_plasma, "tail", tail)
	var hot := _plasma > 0.25
	if hot:
		var pm := sparks.process_material as ShaderMaterial
		pm.set_shader_parameter("flow", -_head * 75.0)
		_param(sparks, "hot_kelvin", clampf(_temp + 150.0, 1300.0, 2000.0))
		sparks.amount_ratio = clampf(_plasma, 0.1, 1.0)
	_spark_left = _run(sparks, hot, _spark_left, delta)


func _update_streaks(rho: float, speed: float, daylight: float, delta: float) -> void:
	var want := (1.0 - exp(-rho / 0.15)) * smoothstep(60.0, 260.0, speed)
	_streak = VfxKit.approach(_streak, want, 0.6, delta)
	var on := _streak > 0.01
	if on:
		var pm := streaks.process_material as ShaderMaterial
		# Real speed past 160 m/s only aliases, so the lines get longer instead.
		pm.set_shader_parameter("flow", -_head * minf(speed, 160.0))
		pm.set_shader_parameter("line_length", clampf(speed / 32.0, 2.0, 11.0))
		# Nothing lights them but the sky.
		var seen := _colour.lerp(Color(0.86, 0.85, 0.83), 0.65) * daylight
		_param(streaks, "colour", Color(seen, 0.20 * _streak))
	streaks.visible = on
	streaks.emitting = on


func _update_dust(state: Dictionary, rho: float, delta: float) -> void:
	var height := maxf(float(state.get("height", 1.0e6)), 0.0)
	var dusty := clampf(float(state.get("dusty", 1.0)), 0, 1)
	var up: Vector3 = state.get("up", Vector3.UP)
	up = up.normalized() if up.length_squared() > 0.01 else Vector3.UP
	var here := global_transform if is_inside_tree() else Transform3D.IDENTITY
	# Main engines count for more the further they point at the ground.
	var aim := maxf((here.basis.z).normalized().dot(-up), 0.0)
	var thrust := maxf(lift, throttle * (0.25 + 0.75 * aim))
	# As high as a Tern would be with the same effect, counted from a ship standing on the ground.
	var clear := maxf(height - _stand, 0.0)
	var like := 4.0 + clear / reach
	var near := clampf(1.0 - like / DUST_CEILING, 0.0, 1.0)
	var want := 0.0 if rho <= 0.0 else pow(near, 0.75) * smoothstep(0.03, 0.6, thrust) * (1.0 - exp(-rho / 0.12)) * dusty
	dust_amount = VfxKit.approach(dust_amount, want, 0.35, delta)
	var on := dust_amount > 0.01 and height < 1.0e5
	var ground := here.origin - up * height
	if on and dust.visible and is_inside_tree() and ground.distance_to(anchor.global_position) > LEFT_BEHIND:
		forget_dust()
	if on:
		if not dust.visible and is_inside_tree():
			anchor.global_transform = Transform3D(_level(up), ground)
		var at := anchor.global_transform.affine_inverse() * ground if is_inside_tree() else Vector3.ZERO
		# Fine dust in the air is paler than the ground it came from.
		var pale := _colour.lightened(0.15)
		var size := sqrt(reach)
		var ring := 6.5 * reach + clear * 0.30
		var pm := dust.process_material as ShaderMaterial
		pm.set_shader_parameter("source", at)
		pm.set_shader_parameter("ring", ring)
		pm.set_shader_parameter("push", lerpf(12.0, 34.0, dust_amount) * minf(size, reach))
		pm.set_shader_parameter("wind", anchor.global_basis.inverse() * Vector3(state.get("wind", Vector3.ZERO)) if is_inside_tree() else Vector3.ZERO)
		pm.set_shader_parameter("size", lerpf(5.0, 10.5, dust_amount) * BILLOW_SIZE[quality] * reach)
		_param(dust, "colour", pale)
		_param(dust, "density", billow_density(lerpf(0.10, 0.42, dust_amount), quality))
		_param(dust, "soft", 2.0 * size)
		dust.amount_ratio = clampf(0.25 + dust_amount, 0.1, 1.0)
		var room := AABB(Vector3(-110, -10, -110), Vector3(220, 60, 220)).grow(60.0 * maxf(reach - 1.0, 0.0))
		dust.visibility_aabb = AABB(room.position + at, room.size).merge(room)
		var radius := (34.0 + 22.0 * dust_amount) * reach
		dust_sheet.transform = Transform3D(Basis.from_scale(Vector3(radius, 1, radius)), at + Vector3(0, 0.35, 0))
		_flow += delta * lerpf(0.5, 1.1, dust_amount) / size
		_param(dust_sheet, "flow", fmod(_flow, 1.0))
		_param(dust_sheet, "ring", ring / radius)
		_param(dust_sheet, "amount", dust_amount)
		_param(dust_sheet, "colour", pale)
	dust_sheet.visible = on
	_dust_left = _run(dust, on, _dust_left, delta)


## Thickness of one billow at this quality, so that all of them together block what high quality blocks.
static func billow_density(at_high: float, level: int) -> float:
	var share: float = BILLOW_EXTRA[level] * BILLOWS[2] / (BILLOWS[level] * pow(BILLOW_SIZE[level], 2.0))
	return 1.0 - pow(1.0 - at_high, share)


static func _level(up: Vector3) -> Basis:
	var side := Vector3.FORWARD if absf(up.z) < 0.9 else Vector3.RIGHT
	var x := up.cross(side).normalized()
	return Basis(x, up, x.cross(up))


func _update_panels() -> void:
	if is_equal_approx(panel_heat, _shown_heat):
		return
	_shown_heat = panel_heat
	var on := panel_heat > 0.002
	for i in panels.size():
		_panel_mats[i].set_shader_parameter("heat", panel_heat)
		if is_instance_valid(panels[i]):
			panels[i].material_overlay = _panel_mats[i] if on else null


## Stops a particle system, then hides it once the last particle is gone. Returns seconds left.
func _run(p: GPUParticles3D, on: bool, left: float, delta: float) -> float:
	left = p.lifetime * 1.1 if on else maxf(left - delta, 0.0)
	if p.emitting != on:
		p.emitting = on
	p.visible = left > 0.0
	return left
