class_name CombatNets
extends Node3D
## Pirate nets: the hub in the middle, the threads that run out from it, a mark for a crew whose scanner shows one,
## and the prompts to spread and to cut one. The server says where they are: crates/tl-server/src/nets.rs.

const GOOD := "snare_net"
## As far as its threads reach there, metres.
const REACH := 12000.0
const SPOKES := 14
## Where the threads that join the spokes cross them, as parts of their length.
const RINGS: Array[float] = [0.15, 0.4, 0.75]
## Threads are drawn to somebody this near, metres.
const SHOWN := 40000.0
## From how far the server lets a person cut, metres, and a little less so that the offer is never refused.
const HAND := 4.5
const COLOUR := Color(0.95, 0.38, 0.22)

var root: Node3D # CombatRoot
## Each net as the server last told it: `mine`, and `cut` from 0 to 1.
var nets: Dictionary[int, Dictionary] = {}
var _drawn: Dictionary[int, Node3D] = {}


## True if the news was about a net.
func on_news(e: Dictionary) -> bool:
	match e["type"]:
		"Net":
			nets[e["id"]] = e
			if not _drawn.has(e["id"]):
				_drawn[e["id"]] = build()
				add_child(_drawn[e["id"]])
		"NetGone":
			nets.erase(e["id"])
			if _drawn.has(e["id"]):
				_drawn[e["id"]].queue_free()
				_drawn.erase(e["id"])
		"Netted", "RoundNet":
			root.ui.state.notice.emit(e["text"], e["tone"])
			if e["type"] == "Netted" and root.state.get("ship", -1) == e["ship"]:
				root._sound("ship/gear_lock", Vector3.ZERO, e["ship"])
		_:
			return false
	CombatHud.nets = nets.keys()
	return true


func clear() -> void:
	for id: int in _drawn:
		_drawn[id].queue_free()
	_drawn.clear()
	nets.clear()
	CombatHud.nets = []


func step() -> void:
	var cam := get_viewport().get_camera_3d()
	for id: int in _drawn:
		var at: Variant = Game.net_at(id)
		_drawn[id].visible = at != null and cam != null and cam.global_position.distance_to(at) < SHOWN
		if _drawn[id].visible:
			_drawn[id].global_position = at


## What a person outside is offered, for `hands.gd`.
func offers(feet: Vector3) -> Array:
	var out := []
	for id: int in nets:
		var at: Variant = Game.net_at(id)
		if at != null and feet.distance_to(at) < HAND + 2.0:
			var cut: float = nets[id]["cut"]
			out.append({"at": at, "reach": HAND, "text": "Cut the net loose" if cut <= 0.0 else "Cutting. Stay by the hub, %d%%" % roundi(cut * 100.0), "order": {"type": "CutNet"}})
	return out


## The hub with its lamp, and the threads.
static func build() -> Node3D:
	var net := Node3D.new()
	var steel := StandardMaterial3D.new()
	steel.albedo_color = Color(0.22, 0.2, 0.19)
	steel.metallic = 0.6
	steel.roughness = 0.5
	var drum := CylinderMesh.new()
	drum.top_radius = 0.34
	drum.bottom_radius = 0.34
	drum.height = 0.5
	drum.radial_segments = 20
	var band := TorusMesh.new()
	band.inner_radius = 0.33
	band.outer_radius = 0.42
	band.rings = 24
	band.ring_segments = 8
	for part: Array in [[drum, 0.0], [band, 0.17], [band, -0.17]]:
		var m := MeshInstance3D.new()
		m.mesh = part[0]
		m.material_override = steel
		m.position.y = part[1]
		net.add_child(m)
	var glow := StandardMaterial3D.new()
	glow.albedo_color = COLOUR
	glow.emission_enabled = true
	glow.emission = COLOUR
	glow.emission_energy_multiplier = 3.0
	var bulb := SphereMesh.new()
	bulb.radius = 0.07
	bulb.height = 0.14
	for y: float in [-0.3, 0.3]:
		var b := MeshInstance3D.new()
		b.mesh = bulb
		b.material_override = glow
		b.position.y = y
		net.add_child(b)
	var lamp := OmniLight3D.new()
	lamp.light_color = COLOUR
	lamp.omni_range = 7.0
	lamp.position.y = 0.6
	net.add_child(lamp)
	# Spokes all round, evenly, and each joined to its nearest three.
	var ways: Array[Vector3] = []
	for i in SPOKES:
		var y := 1.0 - 2.0 * (i + 0.5) / SPOKES
		var turn := i * 2.399963
		ways.append(Vector3(cos(turn) * sqrt(1.0 - y * y), y, sin(turn) * sqrt(1.0 - y * y)))
	for w: Vector3 in ways:
		net.add_child(_thread(w * 0.35, w * REACH))
	for i in SPOKES:
		for j: int in _nearest(ways, i):
			if j > i or not i in _nearest(ways, j):
				for r: float in RINGS:
					net.add_child(_thread(ways[i] * REACH * r, ways[j] * REACH * r))
	return net


static func _nearest(ways: Array[Vector3], i: int) -> Array:
	var near := range(ways.size()).filter(func(j: int) -> bool: return j != i)
	near.sort_custom(func(a: int, b: int) -> bool: return ways[a].distance_to(ways[i]) < ways[b].distance_to(ways[i]))
	return near.slice(0, 3)


static func _thread(from: Vector3, to: Vector3) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	m.mesh = QuadMesh.new()
	var look := ShaderMaterial.new()
	look.shader = DamperThreads.SHADER
	look.set_shader_parameter("width", 0.05)
	look.set_shader_parameter("min_pixels", 2.0)
	look.set_shader_parameter("colour", COLOUR * 0.35)
	m.material_override = look
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	m.ignore_occlusion_culling = true
	DamperThreads.lay(m, from, to)
	return m
