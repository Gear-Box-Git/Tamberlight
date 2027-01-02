## What belongs to the open neck of a suit: the soft seal between the ring and the neck, which shows when the helmet
## is off and keeps the suit from standing open like a bucket, and the lamp on the ring.
## Child of a `PersonRig`. It looks after itself: a new body or suit gets its own, and both go where the ring goes,
## so neither is left in the air when the suit is under everyday clothes.
class_name SuitCollar
extends Node

const STEPS := 48                                  # round the neck
const ROWS := 12                                   # from the ring to the neck
const LIP := 0.012                                 # the inside edge of the ring is within this of its top
const SAG := 0.007                                 # how far the middle hangs
const FOLD := 0.0022                               # and how deep its folds are
const SNUG := 0.0025                               # clear of the neck
const CUFF := 0.014                                # how far it runs up the neck
const WIDEST := 0.105                              # nothing of a neck is farther out than this
const METAL := 0.145                               # and nothing of the hard ring is farther in: inside it hangs its lining
const EVERY := 0.1                                 # seconds between looks at the rig
const NEAR := 24.0

var rig: Node3D
var lamp: SuitLampFitting
var seal: MeshInstance3D

var _ring: MeshInstance3D
var _wait := 0.0

static var _made := {}


## Once for each rig. Later calls only bring it up to date.
static func wear(person: Node3D) -> SuitCollar:
	var s := person.get_node_or_null("SuitCollar") as SuitCollar
	if s != null:
		s.step()
		return s
	s = SuitCollar.new()
	s.name = "SuitCollar"
	s.rig = person
	person.add_child(s)
	s.step()
	return s


## Only the lamp, for a suit that stands still with nobody in it and its helmet on.
static func lamp_on(skeleton: Skeleton3D) -> SuitLampFitting:
	var found := _find(skeleton)
	return SuitLampFitting.make(skeleton, _measured(skeleton, found)[1]) if found[0] != null else null


func _process(dt: float) -> void:
	_wait -= dt
	if _wait <= 0.0:
		_wait = EVERY
		step()


## Brings both up to date with the rig at once.
func step() -> void:
	var skeleton: Skeleton3D = rig.get_skeleton()
	if skeleton == null:
		return
	if not is_instance_valid(_ring) or not skeleton.is_ancestor_of(_ring):
		_fit(skeleton)
	if _ring == null:
		return
	# Levels of detail swap the ring's meshes, but what hides it hides them all.
	var shown := _ring.visible
	lamp.visible = shown
	seal.visible = shown and not rig.has_helmet()
	if seal.layers != _ring.layers:
		for m: VisualInstance3D in [seal] + lamp.find_children("*", "VisualInstance3D", true, false):
			m.layers = _ring.layers


func _fit(skeleton: Skeleton3D) -> void:
	for old: Node in [lamp, seal]:
		if is_instance_valid(old):
			old.free()
	var found := _find(skeleton)
	_ring = found[0]
	if _ring == null:
		return
	var made := _measured(skeleton, found)
	lamp = SuitLampFitting.make(skeleton, made[1])
	seal = MeshInstance3D.new()
	seal.name = "neck_seal"
	seal.mesh = made[0]
	seal.material_override = GearLook.surface("skin_cloth", [], 0.0, 0.05)
	seal.visibility_range_end = NEAR
	seal.layers = 0                                 # `step` gives both the ring's
	var skin := Skin.new()
	for bone: String in ["spine_03", "neck_01"]:
		skin.add_named_bind(bone, skeleton.get_bone_global_rest(skeleton.find_bone(bone)).affine_inverse())
	seal.skin = skin
	skeleton.add_child(seal)
	seal.skeleton = NodePath("..")


## The ring nearest the eye in detail, or null, and then what there is of a neck in it.
static func _find(skeleton: Skeleton3D) -> Array[MeshInstance3D]:
	var out: Array[MeshInstance3D] = [null]
	for m: MeshInstance3D in skeleton.find_children("*", "MeshInstance3D", true, false):
		if m.name.begins_with("ring_neck") and (out[0] == null or m.name.length() < out[0].name.length()):
			out[0] = m
		elif m.name in ["skin_head", "suit_skin"]:
			out.append(m)
	return out


static func _measured(skeleton: Skeleton3D, found: Array[MeshInstance3D]) -> Array:
	var key := found.map(func(m: MeshInstance3D) -> Mesh: return m.mesh)
	if not _made.has(key):
		_made[key] = _measure(skeleton, found[0], found.slice(1))
	return _made[key]


## The seal for this ring and neck, and where the lamp goes on the ring.
static func _measure(skeleton: Skeleton3D, metal: MeshInstance3D, necks: Array[MeshInstance3D]) -> Array:
	var all := _points(metal, skeleton)
	var c := metal.mesh.get_aabb().get_center()
	var ring := PackedVector3Array()
	for p in all:
		if Vector2(p.x - c.x, p.z - c.z).length() > METAL:
			ring.append(p)
	# Round the ring: its top, then the inside edge of that.
	var top := PackedFloat32Array()
	top.resize(STEPS)
	top.fill(-INF)
	for p in ring:
		var i := _way(p, c)
		top[i] = maxf(top[i], p.y)
	var lip := PackedVector2Array()                  # how far out, how high
	lip.resize(STEPS)
	lip.fill(Vector2(INF, 0))
	var edge := Vector3.ZERO
	for p in ring:
		var i := _way(p, c)
		var out := Vector2(p.x - c.x, p.z - c.z).length()
		if p.y > top[i] - LIP and out < lip[i].x:
			lip[i] = Vector2(out, p.y)
		if p.y > top[i] - LIP and i == roundi((TAU - SuitLampFitting.TURN) / TAU * STEPS) and out > Vector2(edge.x - c.x, edge.z - c.z).length() * float(edge != Vector3.ZERO):
			edge = p
	# The neck where the seal ends, a little above the ring.
	var points := all                                # its lining comes up round the neck like a roll collar
	for m in necks:
		points.append_array(_points(m, skeleton))
	var neck := PackedFloat32Array()
	neck.resize(STEPS)
	neck.fill(0.0)
	var joint := skeleton.get_bone_global_rest(skeleton.find_bone("neck_01")).origin
	var middle := Vector3(c.x, 0, 0)
	var band: Array[Vector3] = []
	for p in points:
		if absf(p.y - _height(lip, _way(p, c)) - CUFF * 0.5) < CUFF and Vector2(p.x - joint.x, p.z - joint.z).length() < WIDEST:
			band.append(p)
			middle.z += p.z
	middle.z = middle.z / maxi(band.size(), 1)
	for p in band:
		var i := _way(p, middle)
		neck[i] = maxf(neck[i], Vector2(p.x - middle.x, p.z - middle.z).length())
	neck = _filled(neck)
	for i in 3:
		neck = _smooth(neck, i == 0)
	return [_cloth(c, lip, middle, neck), edge]


static func _cloth(c: Vector3, lip: PackedVector2Array, middle: Vector3, neck: PackedFloat32Array) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_smooth_group(0)
	for i in STEPS + 1:
		var k := i % STEPS
		var way := Vector3(sin(TAU * k / STEPS), 0, -cos(TAU * k / STEPS))
		var from := Vector3(c.x, _height(lip, k), c.z) + way * (lip[k].x if lip[k].x < INF else 0.14)
		var to := Vector3(middle.x, from.y, middle.z) + way * (neck[k] + SNUG)
		for r in ROWS + 1:
			var t := minf(r / float(ROWS - 2), 1.0)
			var p := from.lerp(to, t) - Vector3(0, SAG * sin(PI * t) + FOLD * sin(TAU * 3.0 * t) * sin(PI * t), 0)
			p.y += CUFF * maxf(0, r - ROWS + 2) / 2.0 # the last rows stand up against the neck
			var soft := smoothstep(0.1, 1.0, t)
			st.set_color(Color(0.0, 1.0, 0.5))
			st.set_uv(Vector2(i * 0.5 / STEPS, t * 0.08))
			st.set_bones(PackedInt32Array([0, 1, 0, 0]))
			st.set_weights(PackedFloat32Array([1.0 - soft, soft, 0, 0]))
			st.add_vertex(p)
	var wide := ROWS + 1
	for i in STEPS:
		for r in ROWS:
			var a := i * wide + r
			for v: int in [a, a + wide, a + 1, a + 1, a + wide, a + wide + 1]:
				st.add_index(v)
	st.generate_normals()
	return st.commit()


## The points of a mesh at rest, in the skeleton's space.
static func _points(m: MeshInstance3D, skeleton: Skeleton3D) -> PackedVector3Array:
	var to := skeleton.global_transform.affine_inverse() * m.global_transform if m.is_inside_tree() else m.transform
	var out := PackedVector3Array()
	for s in m.mesh.get_surface_count():
		out.append_array(to * (m.mesh.surface_get_arrays(s)[Mesh.ARRAY_VERTEX] as PackedVector3Array))
	return out


## Which step round the neck a point is at: 0 in front, then to the person's right.
static func _way(p: Vector3, middle: Vector3) -> int:
	return posmod(roundi(atan2(p.x - middle.x, middle.z - p.z) / TAU * STEPS), STEPS)


static func _height(lip: PackedVector2Array, i: int) -> float:
	for off in STEPS:
		for k: int in [posmod(i + off, STEPS), posmod(i - off, STEPS)]:
			if lip[k].x < INF:
				return lip[k].y
	return 0.0


static func _filled(r: PackedFloat32Array) -> PackedFloat32Array:
	var out := r.duplicate()
	for i in STEPS:
		if r[i] == 0.0:
			for off in range(1, STEPS):
				var near := maxf(r[posmod(i + off, STEPS)], r[posmod(i - off, STEPS)])
				if near > 0.0:
					out[i] = near
					break
	return out


## The mean of each step and those beside it. `outside`: of the widest there, to stay clear of what it goes round.
static func _smooth(r: PackedFloat32Array, outside: bool) -> PackedFloat32Array:
	var wide := r.duplicate()
	for i in STEPS if outside else 0:
		wide[i] = maxf(r[i], maxf(r[posmod(i - 1, STEPS)], r[posmod(i + 1, STEPS)]))
	var out := wide.duplicate()
	for i in STEPS:
		out[i] = (wide[posmod(i - 1, STEPS)] + wide[i] * 2.0 + wide[posmod(i + 1, STEPS)]) / 4.0
	return out
