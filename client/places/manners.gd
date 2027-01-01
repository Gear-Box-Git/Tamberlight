class_name Manners
extends RefCounted
## What people who stand about do with themselves: the slate or the mug they have with them, who they talk to
## and whose turn it is. Worked out from the shared clock, so that every player sees the same. PersonRig moves them.

## `Doing` of tl-foot's anim/manner.rs.
enum Doing { NOTHING, WAIT, SPEAK, LISTEN, READ, DRINK, WORK, LEAN, TOAST }

## By the name of a `Busy` of tl-residents.
const BUSY := {"Wait": Doing.WAIT, "Read": Doing.READ, "Drink": Doing.DRINK, "Work": Doing.WORK, "Lean": Doing.LEAN}
## Two people this near who face each other are talking.
const TALK := 1.8
const FACING := 0.5 ## radians off
const TURN := 5.5 ## Seconds before somebody else may speak.


## Puts what they will need for it in their hands. Call it before the rig's layers and shadows are set.
static func equip(rig: Node3D, doing: int) -> void:
	if doing == Doing.DRINK and not rig.has_meta("mug"):
		var mug := StoryProps.make("mug")
		rig.tool_mount().add_child(mug)
		rig.set_meta("mug", mug)
		_light(rig, mug)
	elif doing == Doing.READ and not rig.has_meta("slate"):
		var hands := PersonHands.new()
		hands.rig = rig
		hands.works = true
		rig.add_child(hands)
		hands.wear_slate(UiWristSlate.new().screen_only())
		rig.set_meta("slate", hands.slate)


static func set_doing(rig: Node3D, seed: int, doing: int) -> void:
	rig.set_manner(seed, doing)
	if rig.has_meta("slate"):
		var slate: UiWristSlate = rig.get_meta("slate")
		if doing == Doing.READ:
			slate.open()
		else:
			slate.close()


## Who faces whom: for each of `at` (where they stand, facing -Z), the index of the one they talk to, or -1.
static func pairs(at: Array[Transform3D]) -> PackedInt32Array:
	var out := PackedInt32Array()
	out.resize(at.size())
	out.fill(-1)
	for a in at.size():
		for b in range(a + 1, at.size()):
			if out[a] < 0 and out[b] < 0 and at[a].origin.distance_to(at[b].origin) < TALK and absf(bearing(at[a], at[b].origin)) < FACING and absf(bearing(at[b], at[a].origin)) < FACING:
				out[a] = b
				out[b] = a
	return out


## How far to the left of straight ahead `to` is, in radians.
static func bearing(from: Transform3D, to: Vector3) -> float:
	var v := from.affine_inverse() * to
	return atan2(-v.x, -v.z)


## What one of two who talk does at `seconds`. `pair` is the same number for both, `first` for one of them only.
## Now and then neither has anything to say, and each goes back to their own business.
static func talk(pair: int, first: bool, busy: int, seconds: float) -> int:
	var dice := hash([pair, floori(seconds / TURN + (pair % 100) * 0.01)]) % 100
	var mug := busy == Doing.DRINK
	if dice >= 82:
		return busy
	if (dice < 41) == first:
		return Doing.TOAST if mug else Doing.SPEAK
	return Doing.DRINK if mug else Doing.LISTEN


static func _light(rig: Node3D, it: Node3D) -> void:
	for m: VisualInstance3D in it.find_children("*", "VisualInstance3D", true, false):
		m.layers = rig.light_layer
