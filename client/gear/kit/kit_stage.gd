## The player on the gear screen: what the suit locker shows, with their guns slung where they really hang.
class_name KitStage
extends GearStage

var _sling: GunSling
var _slung := []
var _dressed: Node3D ## a PersonRig in everyday clothes, made the first time they are shown
var _outfit: Variant = null
var _worn_look := [] ## what the one in clothes has on


## GunSling asks its wearer for these two.
class Wearer:
	extends Node3D
	var bones: Skeleton3D
	func get_skeleton() -> Skeleton3D: return bones
	func get_stance() -> int: return 0


## Everyday clothes in place of the armour, as others see it when `Entities.in_clothes`. Null for the armour. Call after show_person.
func show_outfit(body: String, outfit: Variant) -> void:
	_outfit = outfit if ClassDB.class_exists("PersonRig") else null
	_person.visible = _outfit == null
	for i in _lamps.size(): # skin and pale cloth are lost in the light that dark armour needs
		_lamps[i].light_energy = LAMPS[i][1] * (1.0 if _outfit == null else 0.5)
	if _dressed != null and is_instance_valid(_dressed):
		_dressed.visible = _outfit != null
	if _outfit == null:
		return
	if _dressed == null or not is_instance_valid(_dressed):
		_dressed = ClassDB.instantiate("PersonRig")
		_dressed.set("always_animate", true)
		_dressed.call("set_ground_probe", func(from: Vector3, delta: Vector3) -> Dictionary:
			return {} if from.y < 0.0 or from.y + delta.y > 0.0 else {"position": Vector3(from.x, 0, from.z), "normal": Vector3.UP})
		turntable.add_child(_dressed)
		_worn_look = []
	var now := [body, own_look.duplicate(true), _outfit.duplicate(true)]
	if now == _worn_look:
		return
	if _worn_look.is_empty() or _worn_look[0] != body:
		_dressed.call("set_look", "res://assets/character/%s.glb" % body, "res://assets/character/suit_dray_%s.glb" % body, false)
		_dressed.call("set_motion", Vector3.ZERO, Basis(), Vector3.ZERO, 0, 0.0, 0.0)
		SuitCollar.wear(_dressed)
	_worn_look = now
	if own_look.get("body") == body:
		PersonLook.wear(_dressed as PersonRig, own_look)
	PersonClothes.wear(_dressed as PersonRig, body, _outfit, own_look.get("hair", "") in PersonClothes.LONG_HAIR)


## `guns` lists `[id, parts]`. Call after show_person and show_outfit.
func show_guns(guns: Array) -> void:
	var now := [guns.duplicate(true), _wears.duplicate(true), _shown.duplicate(), _worn_look if _outfit != null else []]
	if now == _slung and is_instance_valid(_sling):
		return
	_slung = now
	if is_instance_valid(_sling):
		if _sling.get_parent() is Wearer:
			_sling.get_parent().free()
		else:
			_sling.free()
	if _outfit != null:
		_sling = GunSling.new()
		_dressed.add_child(_sling)
		_sling.set_up(_dressed, guns, [] as Array[Node3D])
		return
	var w := Wearer.new()
	w.bones = _skeleton()
	_person.add_child(w)
	_sling = GunSling.new()
	w.add_child(_sling)
	var on: Array[Node3D] = []
	for slot: String in _held:
		on.append_array(_held[slot])
	_sling.set_up(w, guns, on)
