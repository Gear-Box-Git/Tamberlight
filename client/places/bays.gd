class_name Bays
extends RefCounted
## The hangar bays of a port. One file is a kind of bay, stood up at every mark for it in the port's own file
## and painted with its number. See docs/HANGARS.md; tl_sim::scene stands up the same ones.

## How many numbers any model has painted on it.
const NUMBERS := 26
## From higher than a pit's walls and no further than this, what is in it shows through its open roof.
const PIT_SEEN := 600.0
const PIT_WALLS := 9.0
## The kinds of bay, by the mark that stands each up: its model, which way daylight gets in, and all of its
## rooms with some space to spare, in its own metres.
const KINDS := {
	"hangar": ["corrin_hangar", [Vector3.FORWARD, Vector3.RIGHT], AABB(Vector3(-30, -6, -33), Vector3(68, 36, 75))],  # the main door, and the window of the flat
	"small": ["bay_small", [Vector3.FORWARD], AABB(Vector3(-15, -2, -17), Vector3(30, 14, 38))],
	"large": ["bay_large", [Vector3.FORWARD], AABB(Vector3(-38, -3, -112.5), Vector3(76, 58, 229))],
	"pitsmall": ["pit_small", [Vector3.UP], AABB(Vector3(-15, -2, -18), Vector3(30, 15, 41))],  # a roof that slides open
	"pitmedium": ["pit_medium", [Vector3.UP], AABB(Vector3(-25, -2, -33), Vector3(50, 21, 70))],
}


## Stands the bays that `marks`, the spawns of a port's file, ask for under `under`, in the order of their
## numbers. Only those up to `most`, and a little each frame if `slowly`.
static func stand(under: Node3D, marks: Array, most := NUMBERS, slowly := false) -> Array[Place]:
	var found := []
	for s: Dictionary in marks:
		var mark: PackedStringArray = s.name.split("_origin_")
		if mark.size() == 2 and KINDS.has(mark[0]) and int(mark[1]) <= most:
			found.append([int(mark[1]), KINDS[mark[0]], s])
	found.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
	var out: Array[Place] = []
	for f: Array in found:
		var kind: Array = f[1]
		var h := Place.new()
		h.place = kind[0]
		h.slowly = slowly
		h.openings.assign(kind[1])
		h.position = Place._v(f[2].at)
		h.rotation_degrees.y = f[2].yaw
		h.set_meta("room", kind[2])
		h.set_meta("number", f[0])
		under.add_child(h)
		out.append(h)
		for n in range(1, NUMBERS + 1):  # painted with the number the tower calls it by
			h.show_group("home_%d" % n, n == f[0])
	return out


## The file of the bay that a mark stands up, or "" if it is a mark for something else.
static func file_of(mark: String) -> String:
	var parts := mark.split("_origin_")
	return KINDS[parts[0]][0] if parts.size() == 2 and KINDS.has(parts[0]) else ""


## Whether `eye` looks down on the pit `h`, from no further than it can be made out, with its roof open.
static func seen_from_above(h: Place, eye: Vector3) -> bool:
	var at := h.to_local(eye)
	return at.y > PIT_WALLS and at.length() < PIT_SEEN and h.point_open("door_main_1") > 0.0


## All of a bay's rooms and some space to spare, in its own metres.
static func room_of(h: Place) -> AABB:
	return h.get_meta("room")


## The bay that `eye` is in, or null. The nearest, because the room to spare overlaps at the corners.
static func holding(bays: Array[Place], eye: Vector3) -> Place:
	var home: Place = null
	for h in bays:
		if room_of(h).has_point(h.to_local(eye)) and (home == null or h.to_local(eye).length() < home.to_local(eye).length()):
			home = h
	return home


## Draws a bay's rooms or leaves them out. Its reflections are hidden too, so that
## others come first when there is no room for all: see client/look/mirrors.gd.
static func show(h: Place, on: bool) -> void:
	h.show_inside(on)
	for p in h._reflections:
		p.visible = on


## Lights the number over a bay's door, or not. From inside another bay nobody can see it, and every lamp counts.
static func light_outside(h: Place, on: bool) -> void:
	if h.get_meta("lit", true) != on:
		h.set_meta("lit", on)
		for l: Array in h._lamps:
			if l[0] not in h._inside:
				l[0].visible = on
