## The player on the gear screen: what the suit locker shows, with their guns slung where they really hang.
class_name KitStage
extends GearStage

var _sling: GunSling
var _slung := []


## GunSling asks its wearer for these two.
class Wearer:
	extends Node3D
	var bones: Skeleton3D
	func get_skeleton() -> Skeleton3D: return bones
	func get_stance() -> int: return 0


## `guns` lists `[id, parts]`. Call after show_person.
func show_guns(guns: Array) -> void:
	var now := [guns.duplicate(true), _wears.duplicate(true), _shown.duplicate()]
	if now == _slung and is_instance_valid(_sling):
		return
	_slung = now
	if is_instance_valid(_sling):
		_sling.get_parent().free()
	var w := Wearer.new()
	w.bones = _skeleton()
	_person.add_child(w)
	_sling = GunSling.new()
	w.add_child(_sling)
	var on: Array[Node3D] = []
	for slot: String in _held:
		on.append_array(_held[slot])
	_sling.set_up(w, guns, on)
