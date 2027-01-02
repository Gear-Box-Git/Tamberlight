## A gun as seen: its body, whatever parts are fitted, and its moving pieces.
## It shows what tl-gear decided. Call `show_event` with each GunEvent by name.
class_name GunModel
extends Node3D

const GUNS := "res://assets/gear/guns/%s.glb"
const PARTS := "res://assets/gear/parts/%s.glb"
const PLACES: Array[String] = ["sight", "muzzle", "barrel", "shroud", "grip", "light", "stock", "mag", "handle"]
const MOUNTS := {"grip": "front_grip", "mag": "magazine"}
## Metres a barrel adds. The same numbers as length_mm in data/gear/parts.ron.
const BARREL_ADDS := {"barrel_long": 0.16, "barrel_short": -0.17}
const SEGMENT := 0.04
## How far a stock can go behind the eye before it is in the shoulder.
const EYE_TO_SHOULDER := 0.15
## How far to the right of the eye a stock is really held, so that it lies along the cheek and ends on the shoulder.
const BESIDE_CHEEK := 0.044
## The same from a helmet, which the stock goes under.
const UNDER_HELMET := Vector2(0.13, -0.10)
## Pistols have deep frames, so a replacement handle is made deeper to wrap round them.
const DEEP_HANDLES := {"ostrell_sp2": 1.45, "dray_courier": 1.35, "kettle_pocket": 1.45, "cal_regent": 1.12}
## Guns whose action is worked by hand, and how.
## Degrees a hammer falls. The lever gun's is drawn right back, out of the line of sight.
const HAMMER_FALLS := {"kettle_lever": 52.0}
const BY_HAND := {"harrow_breaker": "pump", "harrow_tamper": "pump", "dray_porter": "pump", "kettle_lever": "lever", "cal_sporting": "bolt_handle"}

## Gap of a shot whose action takes as long as working it after loading may: 0.45 s less the hand's way back.
const WORKS := 0.34

var id := ""
var _model: Node3D
var _rest := {}
var _fitted: Array[Node3D] = []
var _butt := 0.0
var _moves: Dictionary[String, Tween] = {}
var _paint: Array[Color] = []
var _wear := 0.2
var _dirt := 0.05
var _held_open := false
## Its loading, for whoever holds it.
var loading: GunLoading
## The right hand on its lever or bolt.
var work: GunWork
var _ways: Dictionary[String, Array] = {} ## where each piece that is worked by hand began, and its keys


func build(gun: String, parts: Array[String] = [], paint: Array[Color] = [], wear := 0.2, dirt := 0.05) -> void:
	for old in get_children():
		old.free()
	_fitted.clear()
	_moves.clear()
	_rest.clear()
	_ways.clear()
	id = gun
	_paint = paint
	_wear = wear
	_dirt = dirt
	_model = (load(GUNS % gun) as PackedScene).instantiate()
	add_child(_model)
	GearLook.dress(_model, paint, wear, dirt)
	for piece: Node3D in _model.find_children("*", "Node3D", true, false):
		_rest[piece.name] = piece.transform
	# Barrel first, then shroud, because the muzzle and the front end sit on them.
	var order := parts.duplicate()
	order.sort_custom(func(a: String, b: String) -> bool: return _order(a) < _order(b))
	for part: String in order:
		_fit(part)
	_butt = 0.0
	for mesh: MeshInstance3D in find_children("*", "MeshInstance3D", true, false):
		if mesh.visible:
			_butt = maxf(_butt, (model_space(mesh) * mesh.get_aabb()).end.z)
	_held_open = false
	loading = GunLoading.new(self)
	work = GunWork.new(self)


## How it is loaded, from what tl-gear says of it.
func set_feed(feed: String, ammo: String) -> void:
	loading.measure(feed, ammo)


func point(marker: String) -> Node3D:
	return _model.find_child(marker) as Node3D


## Where the eye goes when aiming, on the line of whatever sight is fitted.
func eye() -> Vector3:
	var at := _at("eye")
	for part in _fitted:
		var line := part.find_child("eye_line") as Node3D
		if line:
			at.y = to_local(line.global_position).y
	return at


## The same, but no nearer than the length of the stock lets a person come. From `outside`, the cheek
## matters more than the sights, which only the one who aims looks through.
func eye_shouldered(outside := true, helmet := false) -> Vector3:
	var at := eye()
	at.z = maxf(at.z, _butt - EYE_TO_SHOULDER)
	if outside and _butt > at.z:
		at.x -= UNDER_HELMET.x if helmet else BESIDE_CHEEK
		at.y -= UNDER_HELMET.y if helmet else 0.0
	return at


func set_trigger(held: bool) -> void:
	_pose("trigger", Vector3.ZERO, Vector3(-14, 0, 0) if held else Vector3.ZERO)


## `gap` is seconds between shots, from the gun's rate of fire.
func show_event(event: StringName, value := 0, gap := 0.1) -> void:
	match event:
		&"Shot":
			_shot(gap)
		&"LeverMoving":
			_go("mode_lever", [[0.18, Vector3.ZERO, Vector3(28 * value, 0, 0)]])
		&"MagazineOut", &"MagazineIn", &"Opened", &"RoundIn", &"Closed", &"ReloadDone":
			loading.moment(event)
		&"Worked":
			loading.moment(event)
			# A pump or a lever puts the first round in the chamber. Bolts and slides are drawn by the hand.
			if BY_HAND.get(id, "") in ["pump", "lever"]:
				_shot_action(WORKS, GunLoading.RETURNS_TO_PUMP)
		&"Cleared":
			if BY_HAND.has(id):
				_shot_action(WORKS)
			else:
				_cycle_bolt(0.25)


## Pieces that are away from where they rest. Empty once everything has settled.
func unsettled() -> Array[String]:
	var out: Array[String] = []
	for piece: String in _moves:
		var node := point(piece)
		if node and not node.transform.is_equal_approx(_rest[piece]):
			out.append(piece)
	return out


func _shot(gap: float) -> void:
	# The hammer drops for the shot and is drawn back as the action works.
	_go("hammer", [[0.03, Vector3.ZERO, Vector3(-HAMMER_FALLS.get(id, 30.0), 0, 0)], [minf(gap * 0.6, 0.12), Vector3.ZERO, Vector3.ZERO]])
	var turret := point("cylinder")
	if turret:
		turret.rotate_object_local(Vector3.BACK, TAU / 5)
		_rest["cylinder"] = turret.transform
	_shot_action(gap)


## The action goes back and forward, by itself or by hand.
func _shot_action(gap: float, wait := 0.12) -> void:
	match BY_HAND.get(id, ""):
		"":
			# Break-open guns do nothing until they are opened.
			if not point("barrels"):
				_cycle_bolt(minf(gap * 0.85, 0.09))
		"pump":
			var t := minf(gap * 0.35, 0.22)
			_go("pump", [[wait, Vector3.ZERO, Vector3.ZERO], [t, Vector3(0, 0, 0.075), Vector3.ZERO], [t, Vector3.ZERO, Vector3.ZERO]])
			_cycle_bolt(t * 2, wait)
		"lever":
			var t := minf(gap * 0.35, 0.20)
			_go("lever", [[0.10, Vector3.ZERO, Vector3.ZERO], [t, Vector3.ZERO, Vector3(52, 0, 0)], [t, Vector3.ZERO, Vector3.ZERO]], true)
			work.begin("lever", 0.10, 0.10 + t * 2)
			_cycle_bolt(t * 2, 0.10)
		"bolt_handle":
			# Lift, back, forward, down.
			_go("bolt", [[0.15, Vector3.ZERO, Vector3.ZERO], [0.14, Vector3.ZERO, Vector3(0, 0, 55)], [0.18, Vector3(0, 0, 0.07), Vector3(0, 0, 55)],
					[0.18, Vector3.ZERO, Vector3(0, 0, 55)], [0.14, Vector3.ZERO, Vector3.ZERO]], true)
			work.begin("bolt", 0.15, 0.79)


## The bolt or slide this far back, in metres, and its handle this far up, 0 to 1.
func draw_bolt(back: float, lift := 0.0) -> void:
	_stop("bolt")
	_pose("bolt", Vector3(0, 0, back), Vector3(0, 0, 55.0 * lift if BY_HAND.has(id) else 0.0))


## Whether the bolt or slide stays back, as it does after the last round.
func hold_open(yes: bool) -> void:
	if not id in GunLoading.STAYS_BACK or point("bolt") == null or yes == _held_open:
		return
	_held_open = yes
	# After the last shot it is on its way back, and stays there instead of shutting first.
	slide_bolt((0.03 if point("hand_left").position.z > -0.05 else 0.043) if yes else 0.0, 0.03)


## The bolt or slide goes this far back from wherever it is, in so many seconds.
func slide_bolt(back: float, seconds: float) -> void:
	_go("bolt", [[seconds, Vector3(0, 0, back), Vector3.ZERO]])


## A piece goes back where it rests from wherever it is.
func settle(piece: String, seconds: float) -> void:
	var node := point(piece)
	if node and not node.transform.is_equal_approx(_rest[piece]):
		_go(piece, [[seconds, Vector3.ZERO, Vector3.ZERO]], piece in _ways)


## Seconds since a piece that is worked by hand was set going, or less than nothing when something else has it.
func moved_for(piece: String) -> float:
	var tween: Tween = _moves.get(piece)
	if tween == null or not tween.is_valid() or not _ways.has(piece) or _ways[piece][2] != tween:
		return -1.0
	return tween.get_total_elapsed_time()


## Where such a piece is, in the gun's space, so many seconds after it was set going.
func piece_at(piece: String, seconds: float) -> Transform3D:
	var now: Transform3D = _ways[piece][0]
	for key: Array in _ways[piece][1]:
		var to := _target(piece, key[1], key[2])
		if seconds < key[0]:
			now = now.interpolate_with(to, (1.0 - cos(PI * seconds / key[0])) * 0.5)
			break
		now = to
		seconds -= key[0]
	return model_space(point(piece).get_parent() as Node3D) * now


func _stop(piece: String) -> void:
	if _moves.has(piece) and _moves[piece]:
		_moves[piece].kill()


## A move in the gun's space, as one of its pieces has it.
func in_piece(piece: String, by: Vector3) -> Vector3:
	var node := point(piece)
	if node == null:
		return by
	return (model_space(node.get_parent() as Node3D).basis * (_rest[piece] as Transform3D).basis).inverse() * by


func _cycle_bolt(seconds: float, wait := 0.0) -> void:
	var back := Vector3(0, 0, 0.022 if point("hand_left").position.z > -0.12 else 0.05)
	var keys := [[seconds * 0.4, back, Vector3.ZERO], [seconds * 0.6, Vector3.ZERO, Vector3.ZERO]]
	if wait > 0:
		keys.push_front([wait, Vector3.ZERO, Vector3.ZERO])
	_go("bolt", keys)


## Move a piece through [seconds, offset, degrees] keys measured from where it rests.
## `by_hand`: with a hand on it, so it starts and stops softly and can be asked where it is.
func _go(piece: String, keys: Array, by_hand := false) -> void:
	var node := point(piece)
	if not node:
		return
	if _moves.has(piece) and _moves[piece]:
		_moves[piece].kill()
	var tween := create_tween()
	_moves[piece] = tween
	if by_hand:
		tween.set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
		_ways[piece] = [node.transform, keys, tween]
	for key: Array in keys:
		tween.tween_property(node, "transform", _target(piece, key[1], key[2]), maxf(key[0], 0.001))
	if by_hand:
		tween.tween_interval(GunWork.BACK * 2.0) # the hand goes back to the grip by the same clock


func _pose(piece: String, offset: Vector3, degrees: Vector3) -> void:
	var node := point(piece)
	if node:
		node.transform = _target(piece, offset, degrees)


func _target(piece: String, offset: Vector3, degrees: Vector3) -> Transform3D:
	return (_rest[piece] as Transform3D) * Transform3D(Basis.from_euler(degrees * PI / 180.0), offset)


func _show(piece: String, yes: bool) -> void:
	var node := point(piece)
	if node:
		node.visible = yes


func _order(part: String) -> int:
	return ["barrel", "shroud"].find(part.get_slice("_", 0)) if part.get_slice("_", 0) in ["barrel", "shroud"] else 9


func _at(marker: String) -> Vector3:
	var node := point(marker)
	return to_local(node.global_position) if is_inside_tree() else model_space(node).origin


## Where a part of the gun is in the gun's own space.
func model_space(node: Node3D) -> Transform3D:
	var t := node.transform
	var up := node.get_parent()
	while up is Node3D and up != self:
		t = (up as Node3D).transform * t
		up = up.get_parent()
	return t


func _fit(part: String) -> void:
	var place := part.get_slice("_", 0)
	var marker := "mount_" + str(MOUNTS.get(place, place))
	var mount := point(marker)
	if not mount:
		push_error("gear: %s has no place for %s" % [id, part])
		return
	if place != "mag":
		_show("std_" + str(MOUNTS.get(place, place)), false)
	if part in ["mag_short", "mag_long", "mag_twin"]:
		_reshape_magazine(part)
		return
	var piece := (load(PARTS % part) as PackedScene).instantiate() as Node3D
	piece.name = part
	# Fitted parts ride on whatever their mount rides on, such as a pistol's slide.
	mount.get_parent().add_child(piece)
	piece.position = mount.position
	_fitted.append(piece)
	GearLook.dress(piece, _paint, _wear, _dirt)
	match place:
		"barrel":
			_lay_barrel(piece, part)
		"shroud":
			_lay_shroud(piece)
		"handle":
			piece.scale = Vector3(1.12, 1.0, 1.0) if DEEP_HANDLES.has(id) else Vector3.ONE
			piece.scale.z = DEEP_HANDLES.get(id, 1.0)
		"grip":
			if _has("shroud"):
				piece.position.y = _at("mount_shroud").y - 0.022
		"light":
			_turn_light(piece, mount)
		"mag":
			var magazine := point("mag")
			piece.reparent(magazine)
			if part == "mag_drum":
				for skin: MeshInstance3D in magazine.find_children("*", "MeshInstance3D", false, false):
					skin.visible = skin == piece or piece.is_ancestor_of(skin)
				if magazine is MeshInstance3D:
					(magazine as MeshInstance3D).mesh = null


func _has(place: String) -> bool:
	return _fitted.any(func(p: Node3D) -> bool: return p.name.begins_with(place + "_"))


func _lay_barrel(piece: Node3D, part: String) -> void:
	var muzzle := point("mount_muzzle") if point("mount_muzzle") else point("muzzle")
	var length: float = piece.position.z - muzzle.position.z + BARREL_ADDS.get(part, 0.0)
	# There is always a little barrel left to hold the muzzle.
	length = maxf(length, 0.05)
	(piece.find_child("tube") as Node3D).scale.z = (length - 0.01) / 0.1
	(piece.find_child("tip") as Node3D).position.z = -length
	var shift := piece.position.z - length - muzzle.position.z
	for marker: String in ["mount_muzzle", "muzzle", "std_muzzle"]:
		var node := point(marker)
		if node:
			node.position.z += shift
			_rest[marker] = node.transform


func _lay_shroud(piece: Node3D) -> void:
	var start := piece.position.z
	var end := start - 0.20
	var old := point("std_shroud") as MeshInstance3D
	if old:
		end = old.position.z + old.get_aabb().position.z
	var muzzle := point("mount_muzzle")
	if muzzle:
		end = maxf(end, muzzle.position.z + 0.03)
	var room := maxf(start - end - 0.024, SEGMENT)
	var count := maxi(1, roundi(room / SEGMENT))
	var stretch := room / (count * SEGMENT)
	var first := piece.find_child("segment") as Node3D
	for i in count:
		var s := first if i == 0 else first.duplicate() as Node3D
		if i > 0:
			first.get_parent().add_child(s)
		s.scale.z = stretch
		s.position.z = -0.014 - i * SEGMENT * stretch
	(piece.find_child("tip") as Node3D).position.z = end - start


## Lights are built facing up. Turn them to face away from the barrel on the side the mount is on.
func _turn_light(piece: Node3D, mount: Node3D) -> void:
	var out := _at(mount.name) - _at("muzzle")
	if absf(out.x) > absf(out.y):
		piece.rotation.z = -PI / 2 if out.x > 0 else PI / 2
		if _has("shroud"):
			piece.position.x = 0.020 * signf(out.x)
	elif out.y < 0:
		piece.rotation.z = PI


func _reshape_magazine(part: String) -> void:
	var magazine := point("mag")
	match part:
		"mag_short":
			magazine.scale.y *= 0.72
		"mag_long":
			magazine.scale.y *= 1.35
		"mag_twin":
			var other := magazine.duplicate() as Node3D
			other.name = "mag_second"
			magazine.add_child(other)
			other.transform = Transform3D(Basis.IDENTITY, Vector3(0.027, -0.018, 0))
	_rest["mag"] = magazine.transform
