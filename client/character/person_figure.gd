class_name PersonFigure
## How heavily someone is built, from the sliders of `Look.figure`. Every bone widens what hangs on it across its own
## length, and leaves joints where they are. So skin, clothes, suit and armour change together and still fit one another,
## and no movement changes. Head, hands and feet keep their size: helmets, grips and soles are made for them.

const SLIDERS: Array[String] = ["build", "chest", "belly", "arms", "legs"]
## For each bone without its side: where its far end is, or "" for one that is widened sideways and front to back.
## Then how much each slider adds at 100: [slider, sideways, front to back].
const BONES := {
	"pelvis": ["", [["build", 0.11, 0.11], ["belly", 0.05, 0.11], ["legs", 0.05, 0.05]]],
	"spine_01": ["", [["build", 0.13, 0.14], ["belly", 0.13, 0.27]]],
	"spine_02": ["", [["build", 0.13, 0.14], ["belly", 0.13, 0.27], ["chest", 0.02, 0.03]]],
	"spine_03": ["", [["build", 0.08, 0.1], ["belly", 0.02, 0.05], ["chest", 0.1, 0.14]]],
	"clavicle": ["", [["build", 0.05, 0.1], ["chest", 0.05, 0.14]]],
	"neck_01": ["", [["build", 0.08, 0.08], ["chest", 0.06, 0.06]]],
	"upperarm": ["lowerarm", [["build", 0.13], ["arms", 0.21]]],
	"lowerarm": ["hand", [["build", 0.08], ["arms", 0.14]]],
	"thigh": ["calf", [["build", 0.11], ["legs", 0.18]]],
	"calf": ["foot", [["build", 0.08], ["legs", 0.14]]],
}


## Call again after every change. What is hung on the skeleton later is fitted by itself before it is seen.
static func wear(bones: Skeleton3D, figure: Dictionary) -> void:
	var was: Dictionary = bones.get_meta(&"figure", {})
	var now := {}
	for s in SLIDERS:
		now[s] = clampf(figure.get(s, 0) / 100.0, -1.0, 1.0)
	if was.get("sliders", {}) == now:
		return
	if was.is_empty():
		if now.values().all(func(v: float) -> bool: return v == 0.0):
			return
		was = {"skins": {}}
		bones.set_meta(&"figure", was)
		bones.child_entered_tree.connect(func(n: Node) -> void: _fit_later.call_deferred(n.get_instance_id()))
	was.sliders = now
	was.wide = {}
	for b in bones.get_bone_count():
		var wide := _widened(bones, b, now)
		if wide != Basis.IDENTITY:
			was.wide[bones.get_bone_name(b)] = Transform3D(wide, Vector3.ZERO)
	for plain: Skin in was.skins:
		_bind(was.skins[plain], plain, was.wide)
	for n in bones.get_children():
		fit(n)


## The same for one thing on the skeleton. Call it for what must be measured at once.
static func fit(n: Node) -> void:
	var bones := n.get_parent() as Skeleton3D
	if bones == null or not bones.has_meta(&"figure"):
		return
	var how: Dictionary = bones.get_meta(&"figure")
	if n is BoneAttachment3D:
		for part in n.get_children():
			if part is Node3D and not part is GunModel:
				if not part.has_meta(&"unfitted"):
					part.set_meta(&"unfitted", part.transform)
				part.transform = how.wide.get(n.bone_name, Transform3D.IDENTITY) * part.get_meta(&"unfitted")
		return
	for m: MeshInstance3D in ([n] if n is MeshInstance3D else []) + n.find_children("*", "MeshInstance3D", true, false):
		if m.skin == null:
			continue
		var plain: Skin = m.skin.get_meta(&"plain", m.skin) # whoever copied a mesh copied a fitted skin with it
		if not how.skins.has(plain):
			var own := plain.duplicate() as Skin
			own.set_meta(&"plain", plain)
			_bind(own, plain, how.wide)
			how.skins[plain] = own
		if m.skin != how.skins[plain]:
			m.skin = how.skins[plain]


## How far a point of this bone, at rest and from the bone, moves out.
static func widened(bones: Skeleton3D, bone: String) -> Basis:
	return bones.get_meta(&"figure", {}).get("wide", {}).get(bone, Transform3D.IDENTITY).basis


## By its number, because it may be gone by then.
static func _fit_later(id: int) -> void:
	var n := instance_from_id(id) as Node
	if n != null and n.is_inside_tree():
		fit(n)


static func _bind(own: Skin, plain: Skin, wide: Dictionary) -> void:
	for i in plain.get_bind_count():
		own.set_bind_pose(i, wide.get(plain.get_bind_name(i), Transform3D.IDENTITY) * plain.get_bind_pose(i))


static func _widened(bones: Skeleton3D, bone: int, sliders: Dictionary) -> Basis:
	var name := bones.get_bone_name(bone)
	var side := name.right(2) if name.right(2) in ["_l", "_r"] else ""
	var how: Array = BONES.get(name.trim_suffix(side), [])
	if how.is_empty():
		return Basis.IDENTITY
	var x := 1.0
	var z := 1.0
	for s: Array in how[1]:
		x += sliders[s[0]] * s[1]
		z += sliders[s[0]] * s[-1]
	var turn := bones.get_bone_global_rest(bone).basis.orthonormalized()
	var out := Basis.from_scale(Vector3(x, 1, z))
	if how[0]:
		var along := (bones.get_bone_global_rest(bones.find_bone(how[0] + side)).origin - bones.get_bone_global_rest(bone).origin).normalized()
		var less := 1.0 - x
		out = Basis(Vector3.RIGHT * x + along * along.x * less, Vector3.UP * x + along * along.y * less, Vector3.BACK * x + along * along.z * less)
	return turn.inverse() * out * turn
