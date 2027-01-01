extends RefCounted
## Capture scenes for the ships screen.

const Menus := preload("res://ui/tests/scenes_menus.gd")


static func _open(root: Node, id: String) -> void:
	var s := UiShipsScreen.new()
	Menus._put(root, s)
	s.state.take({"fleet": UiDemo.fleet(), "money": 1500})
	s.chosen = id
	s.refresh()


static func ships_call(root: Node) -> void:
	_open(root, "1")


static func ships_wreck(root: Node) -> void:
	_open(root, "2")


static func ships_coming(root: Node) -> void:
	_open(root, "3")
