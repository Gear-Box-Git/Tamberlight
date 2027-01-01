extends RefCounted
## Capture scenes for a new player's first choice.

const Menus := preload("res://ui/tests/scenes_menus.gd")


static func _open(root: Node) -> UiBeginScreen:
	var s: UiBeginScreen = Menus._put(root, UiBeginScreen.new())
	s.state.take({"begin": UiDemo.begin()})
	return s


static func begin(root: Node) -> void:
	_open(root).first_focus.call_deferred()


## The longest name, and a refusal beside the button.
static func begin_refused(root: Node) -> void:
	var s := _open(root)
	s._choose("hunter")
	s.start()
	s._on_answered("NotAllowed")
	s.first_focus.call_deferred()
