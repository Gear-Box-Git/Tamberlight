class_name PersonHands
extends Node
## Puts the hand tool in a person's right hand and the slate on their left arm, and moves their
## arms to use them. It shows what the server or the player's own input says and decides nothing.

enum Pose { NONE, LOW, AIM, PATCH }

## The tool stays up this long after the trigger is let go.
const STAY_UP := 2.5

## The PersonRig these hands belong to.
@export var rig: Node3D

var tool: HandTool
var slate: UiWristSlate
## Keep the tool up without the trigger, for a player who is aiming.
var aiming := false
## The sealer is held to something in front, not to their own arm.
var outward := false
## Somebody who works on their slate all day: `set_manner` moves the arms, not the slate being open.
var works := false

var _head := &""
var _on := false
var _calm := INF
var _layers := 0
var _straps: SlateStraps


## `head` is a tool head such as &"Beam", or empty for no tool in hand. `on`: it is working now.
func show_tool(head: StringName, on: bool) -> void:
	_on = on and head != &""
	if _head == head:
		return
	_head = head
	if head == &"":
		return
	if tool == null:
		tool = HandTool.new()
		rig.tool_mount().add_child(tool)
		_layers = 0
	tool.visible = true
	tool.select(head)


## The slate this person wears. Other players' slates are `UiWristSlate.new().screen_only()`.
func wear_slate(it: UiWristSlate) -> void:
	if slate != null:
		slate.queue_free()
	if _straps != null:
		_straps.queue_free()
		_straps = null
	slate = it
	_layers = 0
	if it != null:
		rig.slate_mount().add_child(it)
		_straps = SlateStraps.make(rig)
		rig.cradle_mount().add_child(_straps)


## Another player looks at their slate, or puts it away. Only that it is lit can be seen, never what is on it.
func read(on: bool) -> void:
	if slate == null or slate.raised() == on or (not on and slate.fold <= 0.0):
		return
	if on:
		slate.open()
	else:
		slate.close()


func _process(dt: float) -> void:
	step(dt)


func step(dt: float) -> void:
	_calm = 0.0 if _on else _calm + dt
	var pose := Pose.NONE
	if _head != &"":
		pose = Pose.LOW
		if _head == &"Patch" and _on and not outward:
			pose = Pose.PATCH
		elif aiming or _calm < STAY_UP:
			pose = Pose.AIM
	var reading := slate != null and slate.raised()
	# Reading takes the left hand and the eyes, so the tool comes down.
	if reading and pose == Pose.AIM and not _on:
		pose = Pose.LOW
	rig.set_tool(pose)
	rig.set_reading(reading and not works)
	if tool != null:
		tool.set_trigger(_on)
		tool.visible = _head != &"" and rig.get_stance() != 3 # climbing: both hands are on the ladder
	if _straps != null and _straps.step():
		_layers = 0
	if _layers != rig.light_layer:
		_layers = rig.light_layer
		for mount: Node3D in [rig.tool_mount(), rig.slate_mount()]:
			for m: VisualInstance3D in mount.find_children("*", "VisualInstance3D", true, false):
				m.layers = _layers
		if _straps != null:
			for m: VisualInstance3D in _straps.parts():
				m.layers = _layers
