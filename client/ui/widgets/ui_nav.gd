class_name UiNav
extends Node
## Where the four directions lead. Left to itself Godot prefers wide buttons to near ones, so from the first of three
## buttons in a row "right" may go to a wide one above, and the other two can never be reached with a controller.
## This picks the nearest thing straight that way. A control that uses a direction itself still gets it first, and a
## neighbour that a screen has set by hand stays.

const WAYS := {"ui_left": Vector2.LEFT, "ui_right": Vector2.RIGHT, "ui_up": Vector2.UP, "ui_down": Vector2.DOWN}
const SIDES := {"ui_left": SIDE_LEFT, "ui_right": SIDE_RIGHT, "ui_up": SIDE_TOP, "ui_down": SIDE_BOTTOM}

var under: Control
var _settling := 0 ## frames in which what has focus is still brought into view


static func add_to(c: Control) -> void:
	var n := UiNav.new()
	n.under = c
	c.add_child(n, false, Node.INTERNAL_MODE_BACK)


func _ready() -> void:
	under.get_viewport().gui_focus_changed.connect(func(_c: Control) -> void:
		_settling = 3
		set_process(true))
	set_process(false)


## Lists scroll to what gets focus, but a screen that builds its rows anew gives focus before they have a place.
func _process(_dt: float) -> void:
	_settling -= 1
	set_process(_settling > 0)
	var c := under.get_viewport().gui_get_focus_owner()
	if c == null or not under.is_ancestor_of(c):
		return
	var list := _list_of(c)
	while list != null:
		if list.follow_focus: list.ensure_control_visible(c)
		list = _list_of(list)


func _input(e: InputEvent) -> void:
	for a: String in WAYS:
		if e.is_action_pressed(a, true):
			var from := under.get_viewport().gui_get_focus_owner()
			if from != null and under.is_visible_in_tree() and under.is_ancestor_of(from):
				_point(from, a)
			return


func _point(from: Control, a: String) -> void:
	var side: Side = SIDES[a]
	var ours: Array = from.get_meta("nav", [])
	if not from.get_focus_neighbor(side).is_empty() and not side in ours:
		return
	var to := nearest(from, WAYS[a])
	if to == null:
		to = nearest(from, WAYS[a], true)
	from.set_focus_neighbor(side, from.get_path_to(to if to != null else from))
	if not side in ours:
		from.set_meta("nav", ours + [side])


## `hidden` also takes what another list has scrolled out of sight; it scrolls into view.
func nearest(from: Control, way: Vector2, hidden := false) -> Control:
	var list := _list_of(from)
	var best: Control = null
	var least := INF
	for c: Control in under.find_children("*", "Control", true, false):
		if c == from or c.focus_mode != Control.FOCUS_ALL or not c.is_visible_in_tree() or (c is BaseButton and c.disabled):
			continue
		if c.is_ancestor_of(from) or from.is_ancestor_of(c):
			continue
		# Rows scrolled out of a list count for the others in it, and for nobody else.
		var together := list != null and list.is_ancestor_of(c)
		var at := from.get_global_rect() if together or hidden else _shows(from)
		var r := c.get_global_rect() if together or hidden else _shows(c)
		if r.size.x < 1.0 or r.size.y < 1.0:
			continue
		# A map fills the screen with its buttons on top, so there its middle counts.
		if at.encloses(r): at = Rect2(at.get_center(), Vector2.ZERO)
		elif r.encloses(at): r = Rect2(r.get_center(), Vector2.ZERO)
		# From edge to edge along the way, how far off to the side, and between equals how well they line up.
		var flat := way.x != 0.0
		var ahead := (r.position.x - at.end.x if way.x > 0.0 else at.position.x - r.end.x) if flat else (r.position.y - at.end.y if way.y > 0.0 else at.position.y - r.end.y)
		if ahead < -4.0:
			continue
		var off := (r.position - at.position).abs()
		var gap := maxf(r.position.y - at.end.y, at.position.y - r.end.y) if flat else maxf(r.position.x - at.end.x, at.position.x - r.end.x)
		var far := ahead + maxf(gap, 0.0) * 2.0 + (off.y if flat else off.x) * 0.01
		if far < least:
			least = far
			best = c
	return best


func _list_of(c: Control) -> ScrollContainer:
	var p := c.get_parent()
	while p != null and p != under:
		if p is ScrollContainer: return p
		p = p.get_parent()
	return null


## The part of a control that its lists let show.
func _shows(c: Control) -> Rect2:
	var out := c.get_global_rect()
	var p := c.get_parent()
	while p != null and p != under:
		if p is ScrollContainer: out = out.intersection(p.get_global_rect())
		p = p.get_parent()
	return out
