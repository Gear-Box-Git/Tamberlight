extends RefCounted
## Capture scenes for company wars.

const Menus := preload("res://ui/tests/scenes_menus.gd")


static func _open(root: Node, group: String, chosen := "") -> UiWarScreen:
	var s := UiWarScreen.new()
	Menus._put(root, s)
	s.state.take({"social": UiDemo.war()})
	s.group = group
	s.chosen = chosen
	s.refresh()
	return s


static func war_on(root: Node) -> void:
	_open(root, UiWarScreen.WARS)


static func war_offer(root: Node) -> void:
	_open(root, UiWarScreen.WARS, "war:302")


static func war_terms(root: Node) -> void:
	var s := _open(root, UiWarScreen.CHALLENGE)
	s._next_goal()


static func war_ships(root: Node) -> void:
	_open(root, UiWarScreen.SHIPS)
