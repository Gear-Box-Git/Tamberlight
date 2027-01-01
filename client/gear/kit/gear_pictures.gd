## Small pictures of gear for lists, taken of the models themselves, so a gun shows the parts it really has.
## Each is taken once while the game runs. One a frame at most, so a full locker does not hold up the game.
class_name GearPictures
extends Node

const SIZE := Vector2i(256, 168)
const LONG := Vector2i(384, 128) ## for guns
const BRASS := Color("b08a45")
## For rounds, how long and wide in millimetres, and what the tip looks like: [length, width, case, tip, pointed]
const ROUNDS := {"Mm9": [30, 10, BRASS, "9a5a3a", true], "Mm68": [56, 11, BRASS, "9a5a3a", true], "Mm86": [70, 13, BRASS, "9a5a3a", true], "Mm102": [95, 18, BRASS, "9a5a3a", true],
	"Long44": [42, 12, BRASS, "75706a", true], "Shell12": [66, 20, "8a2f26", "8a2f26", false], "Shell40": [90, 40, "56603f", "b9a03c", true], "Slug4": [44, 5, "9aa3a8", "9aa3a8", true],
	"CellVolt": [60, 24, "2d3a46", "6fc6e8", false], "PodAmber": [52, 26, "5a4634", "e8a24a", true], "Gas": [80, 30, "b4b0a4", "c0602c", false]}

static var _made := {}

var _queue: Array = [] ## [key, thing, calls]
var _view: SubViewport
var _table: Node3D
var _camera: Camera3D
var _busy := false


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS


## Calls `done` with the picture, now or a little later. Never without a screen to draw on.
func want(thing: Dictionary, done: Callable) -> void:
	var key := "%s %s %s" % [thing["kind"], thing["id"], thing["parts"]]
	if _made.has(key):
		done.call(_made[key])
		return
	if DisplayServer.get_name() == "headless":
		return
	for q: Array in _queue:
		if q[0] == key:
			q[2].append(done)
			return
	_queue.append([key, thing, [done]])


func forget_wishes() -> void:
	_queue.clear()


func _process(_dt: float) -> void:
	if not _busy and not _queue.is_empty():
		_busy = true
		await _take(_queue.pop_front())
		_busy = false


func _take(q: Array) -> void:
	if _view == null:
		_build()
	var thing: Dictionary = q[1]
	_view.size = LONG if thing["kind"] == "gun" else SIZE
	var model := _model(thing)
	if model == null:
		return
	_view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	await get_tree().process_frame # bones take their places
	if not is_inside_tree():
		return
	_frame(model)
	await RenderingServer.frame_post_draw
	if not is_inside_tree():
		return
	var image := _view.get_texture().get_image()
	_view.render_target_update_mode = SubViewport.UPDATE_DISABLED
	for c in _table.get_children():
		c.free()
	if image == null or image.is_empty():
		return
	image.generate_mipmaps()
	_made[q[0]] = ImageTexture.create_from_image(image)
	for done: Callable in q[2]:
		if done.is_valid():
			done.call(_made[q[0]])


func _build() -> void:
	_view = SubViewport.new()
	_view.size = SIZE
	_view.own_world_3d = true
	_view.transparent_bg = true
	_view.msaa_3d = Viewport.MSAA_4X
	_view.render_target_update_mode = SubViewport.UPDATE_DISABLED
	add_child(_view)
	var sky := Environment.new()
	sky.background_mode = Environment.BG_COLOR
	sky.background_color = Color(0, 0, 0, 0)
	sky.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	sky.ambient_light_color = Color("c4d0d4")
	sky.ambient_light_energy = 0.9
	sky.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	var dome := Sky.new()
	dome.sky_material = ProceduralSkyMaterial.new()
	sky.sky = dome
	var w := WorldEnvironment.new()
	w.environment = sky
	_view.add_child(w)
	for lamp: Array in [[Vector3(-40, 35, 0), 1.7], [Vector3(-15, -120, 0), 0.9]]:
		var l := DirectionalLight3D.new()
		l.rotation_degrees = lamp[0]
		l.light_energy = lamp[1]
		_view.add_child(l)
	_table = Node3D.new()
	_view.add_child(_table)
	_camera = Camera3D.new()
	_camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	_camera.near = 0.01
	_camera.far = 20.0
	_view.add_child(_camera)


## The model, on the table and turned its best side to the camera.
func _model(t: Dictionary) -> Node3D:
	var turn := Node3D.new()
	_table.add_child(turn)
	var id: String = t["id"]
	match t["kind"]:
		"gun":
			var g := GunModel.new()
			turn.add_child(g)
			var parts: Array[String] = []
			parts.assign(t["parts"])
			g.build(id, parts)
			turn.rotation_degrees = Vector3(8, 82, 0)
		"piece": _piece(turn, id)
		"magazine":
			var gun := _open("res://assets/gear/guns/%s.glb" % id)
			var mag: Node3D = gun.find_child("mag", true, false) if gun != null else null
			if mag == null:
				turn.add_child(_rounds(str(t.get("ammo", "Mm68"))))
			else:
				mag.owner = null
				mag.get_parent().remove_child(mag)
				turn.add_child(mag)
				GearLook.dress(turn, [], 0.2, 0.05)
			if gun != null:
				gun.free()
			turn.rotation_degrees = Vector3(10, 60, 0)
		"round":
			turn.add_child(_rounds(id))
			turn.rotation_degrees = Vector3(18, 20, 0)
		"dressing":
			turn.add_child(_dressing())
			turn.rotation_degrees = Vector3(24, 32, 0)
		"supplies":
			turn.add_child(_supplies())
			turn.rotation_degrees = Vector3(22, 30, 0)
		_:
			var made := _open("res://assets/gear/%s/%s.glb" % [{"part": "parts", "blade": "blades", "thrown": "thrown"}.get(t["kind"], "parts"), id])
			if made == null:
				turn.free()
				return null
			turn.add_child(made)
			GearLook.dress(made, [], 0.2, 0.05)
			turn.rotation_degrees = Vector3(10, 70 if t["kind"] != "thrown" else 30, 0)
	return turn


static func _open(path: String) -> Node3D:
	return (load(path) as PackedScene).instantiate() as Node3D if ResourceLoader.exists(path) else null


## Armour is made to hang on bones, so it is worn by somebody who cannot be seen.
func _piece(turn: Node3D, id: String) -> void:
	var bits := id.split("_")
	var who := _open("res://assets/character/%s.glb" % ("body_m" if bits[2] == "skin" else "suit_dray_body_m"))
	turn.add_child(who)
	var bones: Skeleton3D = who.find_children("*", "Skeleton3D", true, false)[0]
	GearPoses.strike(bones, "stand")
	SuitLook.dress(who, bits[0])
	var keep: Array = {"skin": ["suit_skin"], "pressure": ["suit_pressure", "ring_neck", "ankles"]}.get(bits[2], [])
	for m: MeshInstance3D in who.find_children("*", "MeshInstance3D", true, false):
		m.visible = str(m.name) in keep
	if keep.is_empty():
		for h in ArmourModel.wear(bones, ArmourModel.BONES, bits[0], bits[1], bits[2], [], 0.1, 0.05, "body_m"):
			# One arm is enough, and boots without the gloves, or there is mostly air between them.
			if bits[2] == "boots" and not "foot" in str(h.name) and not "shin" in str(h.name) or bits[2] == "arms" and str(h.name).ends_with("_l"):
				h.visible = false
	turn.rotation_degrees = Vector3(6, 28 if bits[2] == "pack" else 155, 0)
	if bits[2] == "arms":
		turn.basis = Basis(Vector3.BACK, deg_to_rad(65)) * turn.basis # along the picture, so that it can be larger


static func _look(colour: Variant, metal := 0.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(colour)
	m.metallic = metal
	m.roughness = 0.4 if metal > 0.0 else 0.75
	return m


static func _solid(mesh: PrimitiveMesh, look: Material, at := Vector3.ZERO) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	mesh.material = look
	m.mesh = mesh
	m.position = at
	return m


static func _rod(wide: float, top: float, long: float) -> CylinderMesh:
	var c := CylinderMesh.new()
	c.bottom_radius = wide / 2.0
	c.top_radius = top / 2.0
	c.height = long
	return c


static func _rounds(ammo: String) -> Node3D:
	var r: Array = ROUNDS.get(ammo, ROUNDS["Mm68"])
	var long: float = r[0] / 1000.0
	var wide: float = r[1] / 1000.0
	var out := Node3D.new()
	var body := _look(r[2], 0.8 if r[2] is Color or ammo == "Slug4" else 0.1)
	var tip := _look(r[3], 0.6 if r[4] else 0.1)
	for i in 3:
		var x := (i - 1) * wide * 1.25
		var z := absf(i - 1) * wide * 0.5
		out.add_child(_solid(_rod(wide, wide, long * 0.68), body, Vector3(x, long * 0.34, z)))
		out.add_child(_solid(_rod(wide * 0.86, wide * (0.25 if r[4] else 0.86), long * 0.32), tip, Vector3(x, long * 0.84, z)))
		out.add_child(_solid(_rod(wide * 1.08, wide * 1.08, long * 0.05), _look(BRASS, 0.8), Vector3(x, long * 0.025, z)))
	return out


## A rolled dressing with its paper band.
static func _dressing() -> Node3D:
	var out := Node3D.new()
	var cloth := _look("d9d3c4")
	for at: Vector3 in [Vector3(0, 0.022, 0), Vector3(0.05, 0.022, 0.012)]:
		var roll := _solid(_rod(0.044, 0.044, 0.075), cloth, at)
		roll.rotation_degrees.x = 90
		out.add_child(roll)
		var band := _solid(_rod(0.0455, 0.0455, 0.022), _look("4f8d86"), at)
		band.rotation_degrees.x = 90
		out.add_child(band)
	return out


## The clinic's box: pale, with a green band and a handle.
static func _supplies() -> Node3D:
	var out := Node3D.new()
	var box := BoxMesh.new()
	box.size = Vector3(0.28, 0.16, 0.18)
	out.add_child(_solid(box, _look("d4d2c6"), Vector3(0, 0.08, 0)))
	var band := BoxMesh.new()
	band.size = Vector3(0.284, 0.035, 0.184)
	out.add_child(_solid(band, _look("4f8d86"), Vector3(0, 0.095, 0)))
	for x: float in [-0.05, 0.05]:
		out.add_child(_solid(_rod(0.012, 0.012, 0.03), _look("3b4144", 0.5), Vector3(x, 0.17, 0)))
	var grip := _solid(_rod(0.014, 0.014, 0.115), _look("3b4144", 0.5), Vector3(0, 0.187, 0))
	grip.rotation_degrees.z = 90
	out.add_child(grip)
	return out


## As large as fits in the picture.
func _frame(of: Node3D) -> void:
	var box := AABB()
	for m: VisualInstance3D in of.find_children("*", "MeshInstance3D", true, false):
		if m.is_visible_in_tree():
			var b := m.global_transform * m.get_aabb()
			box = b if box.size == Vector3.ZERO else box.merge(b)
	var middle := box.get_center()
	_camera.position = middle + Vector3(0, 0, box.size.z * 0.5 + 1.0)
	var ratio := _view.size.x / float(_view.size.y)
	_camera.size = maxf(maxf(box.size.y, box.size.x / ratio), 0.01) * 1.08
