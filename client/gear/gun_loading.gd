## How a gun is loaded, for those who watch: the gun turns to show where the rounds go in, the left
## hand takes the old magazine away and brings another, and the pieces move under the hand that moves
## them. tl-gear decides when each thing happens; this keeps time with its events.
##
## Points are in the gun's own space: the right hand's grip is the origin, -Z is out of the barrel.
class_name GunLoading
extends RefCounted

## When tl-gear says so, as shares of the time a whole load takes.
const OUT := 0.3
const IN := 0.7
const WORKED := 0.9 ## the bolt or slide of a gun that was empty
const OPENED := 0.25
const FILLED := 0.75
## The pack is searched this much longer.
const FROM_PACK := 1.9
## It gets no further than this past a moment that tl-gear has not told of yet. Hurt arms load at half the pace or less.
const AHEAD := 0.01
## How fast it makes up for a moment that came before it was ready for it, in loads a second.
const CATCHES_UP := 1.5
## How many times slower than it should be the first moment may come, before this must have been broken off with
## nobody saying so: two bad arms take nearly five times as long. Later ones are only this much behind the first.
const WAITS := 5.0
const WAITS_ON := 1.6
## Seconds in which the hand leaves whatever it was on its way to when loading starts again.
const JOINS := 0.22
## Seconds in which pieces left half way go back where they belong, and in which the hand does.
const SETTLES := 0.14
const RETURNS := 0.28
## The same for a pump, which has to be worked before the gun can fire again.
const RETURNS_TO_PUMP := 0.2
## What the hand does with its fingers, as PersonRig.set_loading takes it.
enum Grasp { HOLD, WRAP, PINCH, PALM }
## A slide or bolt that stays back after the last round.
const STAYS_BACK := ["ostrell_sp2", "ostrell_pd3", "ostrell_p9", "ostrell_sg8", "ostrell_lr9", "dray_courier", "cal_regent"]
## Below this a long gun has nothing but its magazine, metres.
const UNDERSIDE := 0.02
## What is left showing for a hand to wrap round, metres. Less is taken by its foot.
const WRAPS := 0.07
## How the gun is turned: degrees the muzzle goes up, to the left, and the top goes to the left. Then metres it moves.
const TURNS := {
	"pistol": [Vector3(20, 14, -22), Vector3(-0.03, 0.07, 0.02)],
	"long": [Vector3(15, 6, -26), Vector3(-0.02, 0.07, 0.01)],
	"under": [Vector3(12, 14, -52), Vector3(-0.03, 0.07, 0.0)],
	"side": [Vector3(6, 36, 34), Vector3(-0.07, 0.05, -0.09)],
	"wheel": [Vector3(-8, 26, -24), Vector3(-0.05, 0.10, -0.05)],
	"break": [Vector3(14, 12, -10), Vector3(-0.03, 0.06, 0.0)],
}
## While the left hand works a bolt whose handle is on the right, or on the left.
const TO_REACH := {1: Vector3(12, 14, 24), -1: Vector3(12, 6, -20)}
const DROP := -32.0 ## degrees that barrels hang when open
const SWING := Vector3(-0.036, -0.008, 0.0) ## where a cylinder is when it is out
## Rounds that are held in the fingers: half as wide, as long, metres, and the colour of the case.
const ROUNDS := {
	"Shell12": [0.0095, 0.068, "8c2f22"], "Shell40": [0.019, 0.098, "5b6250"], "Long44": [0.0058, 0.041, "a5733c"],
}

## The gun hangs in the hands like something with weight: it is late to follow, and swings a little past. How fast it
## comes round, in radians a second, for the lightest and the heaviest, and how soon it rests (1 does not swing past).
const LIGHT := 19.0
const HEAVY := 11.5
const RESTS := 0.62
## Pushes at each moment: degrees a second as in TURNS, then metres a second.
const PUSHES := {
	&"MagazineOut": [Vector3(75, 0, 30), Vector3(0.0, 0.10, 0.0)],
	&"MagazineIn": [Vector3(95, 0, -45), Vector3(0.0, 0.34, 0.03)],
	&"Opened": [Vector3(-90, 0, 20), Vector3(0.0, -0.16, 0.0)],
	&"RoundIn": [Vector3(28, -18, 0), Vector3(0.0, 0.07, -0.07)],
	&"Worked": [Vector3(-60, 10, 25), Vector3(0.0, 0.0, -0.26)],
	&"Closed": [Vector3(120, 0, -25), Vector3(0.0, 0.20, 0.0)],
}

## Seen from the holder's own eyes, it is held further up and out, where they look.
const BEFORE_EYES := Vector3(-0.035, 0.085, -0.07)

var active := false
var own_eyes := false
var t := -1.0
var empty := false
## The magazine was taken out, and none has gone in since.
var bare := false
## Whether the gun is to be seen, and so what the hand carries for it.
var shown := true
## What the holder needs each frame: how the gun is turned and moved, and where the left hand is.
var turn := Quaternion.IDENTITY
var shift := Vector3.ZERO
var hand := Vector3.ZERO ## the middle of the palm
var fingers := Vector3.FORWARD
var palm := Vector3.RIGHT
var away := 0.0 ## 0 with the hand where it holds the gun, 1 at `hand`
var belt := 0.0 ## 1 with the hand at the belt instead
var grasp := Grasp.WRAP
var look := 0.0 ## how much they look down at it, unless these are the holder's own eyes

var _gun: GunModel
var _feed := "Magazine"
var _seconds := 2.0
var _way := "long"
var _first := true ## of a gun that takes one round at a time
var _open := 0.0 ## barrels or cylinder
var _after := 1.0 ## 0 to 1 since the last round of a tube went in
var _tilt := 0.0
var _quick := LIGHT
var _ang := Vector3.ZERO ## where the gun is, as in TURNS, and how fast it goes
var _ang_v := Vector3.ZERO
var _pos := Vector3.ZERO
var _pos_v := Vector3.ZERO
var _clock := 0.0
var _axis := Vector3.DOWN ## the way a magazine comes out
var _depth := 0.08
var _grab: Array = [] ## palm, fingers, palm's way, grasp
var _round_by := 0.0 ## how far out to the left the hand goes round a gun that it holds from above
var _handle: Array = []
var _side := 1
var _travel := 0.05
var _gate := Vector3.ZERO ## where a loose round goes in, and the way it goes
var _into := Vector3.FORWARD
var _at: Array[Vector3] = [] ## each round in the hand, from the middle of them
var _round: Array = []
var _held: Node3D ## what the hand carries, under the left hand
var _rel := Transform3D.IDENTITY
var _none := false ## no old magazine to take out
var _unseen := false ## in the pouch, with the hand
var _told := 0.0 ## the last moment that tl-gear told of
var _waited := 0.0 ## whole loads since then
var _pace := 1.0 ## how many times slower than it should be this one goes, by the moments so far
var _joined := 1.0 ## 0 to 1 since the hand was sent somewhere else
var _joins := JOINS
var _was := {} ## where the hand was then
var _goes := [0.0, 0.0, Vector3.ZERO] ## how fast `away`, `belt` and `hand` change
var _returns := RETURNS


func _init(gun: GunModel) -> void:
	_gun = gun


## Measure the gun once it is built.
func measure(feed: String, ammo: String) -> void:
	_feed = feed
	_round = ROUNDS.get(ammo, [])
	_quick = lerpf(LIGHT, HEAVY, clampf((_box(_points("body")).size.z - 0.15) / 0.9, 0.0, 1.0))
	var pistol := _gun.point("hand_left").position.z > -0.05
	if feed == "Magazine":
		_way = "pistol" if pistol else "long"
		_measure_magazine(pistol)
	elif feed == "Tube":
		_way = "wheel" if _gun.point("cylinder") else "side" if _gun.id == "kettle_lever" else "under"
		_measure_gate()
	else:
		_way = "break"
		_measure_breech()
	_measure_handle(pistol)


func _measure_magazine(pistol: bool) -> void:
	var points := _points("mag")
	if points.is_empty():
		return
	var box := _box(points)
	# It comes out the way it leans: from the middle of its top to the middle of its foot.
	var ends := [Vector3.ZERO, Vector3.ZERO]
	var many := [0, 0]
	for p: Vector3 in points:
		var share := (p.y - box.position.y) / maxf(box.size.y, 0.001)
		if share < 0.2 or share > 0.8:
			var i := 0 if share > 0.8 else 1
			ends[i] += p
			many[i] += 1
	var body := _box(_points("body"))
	_round_by = 0.14 - body.position.x if _gun.point("hand_left").position.y > body.get_center().y + 0.05 else 0.0
	_axis = Vector3.DOWN
	if pistol and many[0] > 0 and many[1] > 0:
		_axis = (ends[1] / many[1] - ends[0] / many[0]).normalized()
	var showing := UNDERSIDE - box.position.y
	_depth = box.size.y + 0.01 if pistol else clampf(box.end.y - UNDERSIDE + 0.015, 0.05, 0.11)
	var middle := box.get_center()
	if pistol or showing < WRAPS or box.size.z > 0.2:
		# By the foot, from below.
		var foot := Vector3(0.0, box.position.y, middle.z if not pistol else ends[1].z / maxf(many[1], 1))
		_grab = [foot + Vector3(-0.004, -0.02, 0.0), Vector3(0.62, 0.12, -0.78), Vector3(0.05, 0.99, 0.1), Grasp.PALM]
	else:
		var y := lerpf(box.position.y, UNDERSIDE, 0.42)
		_grab = [Vector3(box.position.x - 0.028, y, middle.z + 0.004), Vector3(0.34, 0.2, -0.92), Vector3(0.93, 0.0, 0.35), Grasp.WRAP]


## Where rounds go into a tube, or into a cylinder that has been swung out.
func _measure_gate() -> void:
	_at = [Vector3.ZERO]
	var long: float = _round[1] if not _round.is_empty() else 0.05
	match _way:
		"wheel":
			var box := _box(_points("cylinder"))
			_gate = Vector3(0.0, box.end.y - 0.009, box.end.z + 0.002) + SWING
			_into = Vector3.FORWARD
		"side":
			_gate = _gun.point("eject").position + Vector3(0.004, -0.028, 0.045)
			_into = Vector3(-0.5, 0.0, -0.87).normalized()
		_:
			var trigger := _gun.point("trigger").position
			_gate = Vector3(0.0, _under(trigger.z - 0.075), trigger.z - 0.05 - long * 0.5)
			_into = Vector3(0.0, 0.42, -0.9).normalized()


func _measure_breech() -> void:
	var barrels := _gun.point("barrels")
	var box := _box(_points("barrels"))
	var bore := _gun.point("muzzle").position if _gun.point("muzzle").get_parent() == barrels else Vector3.ZERO
	var line := barrels.position + bore
	_gate = Vector3(0.0, line.y, box.end.z) - barrels.position
	_into = Vector3.FORWARD
	_at = [Vector3.ZERO]
	if not _round.is_empty() and _round[0] < 0.015:
		# Two barrels side by side, or one over the other.
		var apart := 0.0125
		var side := Vector3.RIGHT if _gun.id == "kettle_twelve" else Vector3.UP
		_at = [side * apart, side * -apart]


func _measure_handle(pistol: bool) -> void:
	_handle = []
	var points := _points("bolt")
	if points.is_empty() or _feed != "Magazine":
		return
	var box := _box(points)
	_travel = 0.034 if pistol else 0.05
	if box.position.z > 0.03:
		# A plunger behind the hand, as Reef guns have. It draws itself.
		_travel = 0.022
		return
	if pistol or absf(box.position.x) < 0.02 and box.end.x < 0.02:
		# The back of a slide, from the left, so that the holder still sees it.
		_side = 0
		var z := box.end.z - 0.022
		_handle = [Vector3(-0.034, box.end.y - 0.004, z + 0.02), Vector3(0.42, 0.16, -0.89), Vector3(0.86, -0.42, 0.28), Grasp.PINCH]
		return
	_side = 1 if box.end.x > -box.position.x else -1
	# The handle is what sticks out furthest.
	var tip := Vector3.ZERO
	var n := 0
	for p: Vector3 in points:
		if p.x * _side > (box.end.x if _side > 0 else -box.position.x) - 0.008:
			tip += p
			n += 1
	tip /= maxi(n, 1)
	if _side > 0:
		_handle = [tip + Vector3(-0.004, 0.026, -0.004), Vector3(0.86, -0.42, -0.28), Vector3(-0.42, -0.9, 0.05), Grasp.PINCH]
	else:
		_handle = [tip + Vector3(-0.026, 0.006, -0.006), Vector3(0.3, 0.45, -0.84), Vector3(0.95, -0.1, 0.28), Grasp.PINCH]


# What tl-gear says

func begin(was_empty: bool, seconds: float) -> void:
	_let_fall()
	# It may have been broken off a moment ago, with the hand still on its way back.
	_send(JOINS)
	active = true
	t = 0.0
	empty = was_empty
	_seconds = maxf(0.2, seconds)
	_first = true
	_after = 1.0
	_told = 0.0
	_waited = 0.0
	_pace = 1.0
	_none = bare
	_unseen = false
	_gun._held_open = false
	_returns = RETURNS
	if empty and _feed == "Magazine" and _gun.id in STAYS_BACK:
		_gun.slide_bolt(_travel * 0.86, 0.06)


func moment(event: StringName) -> void:
	if active and PUSHES.has(event):
		var how := _quick / LIGHT
		_ang_v += (PUSHES[event][0] as Vector3) * how
		_pos_v += (PUSHES[event][1] as Vector3) * how
	match event:
		&"MagazineOut":
			bare = bare or active # whoever came into view half way through shows it whole
			_tell(OUT)
		&"MagazineIn":
			bare = false
			if not active:
				_gun._show("mag", true)
			_tell(IN)
		&"Opened":
			_tell(OPENED)
			_fling(2 if empty and _at.size() > 1 else 1)
		&"RoundIn":
			if _feed == "Tube":
				_first = false
				_drop_held()
				_pace = clampf(_waited, 1.0, 6.0)
				_waited = 0.0
				t = 0.0
			else:
				_tell(FILLED)
		&"Worked":
			_tell(WORKED)
			if _gun.point("pump"):
				_returns = RETURNS_TO_PUMP
		&"ReloadDone":
			stop()


## tl-gear says that it is this far. Whoever is behind hurries, and whoever was ahead has waited.
func _tell(moment_at: float) -> void:
	if active and moment_at > _told:
		_pace = clampf(_waited / (moment_at - _told), 1.0, 6.0)
		_told = moment_at
		_waited = 0.0


## The next moment to be told of, or the end.
func _next() -> float:
	var moments: Array = {"Magazine": ([] if _none else [OUT]) + ([IN, WORKED] if empty else [IN]), "Break": [OPENED, FILLED]}.get(_feed, [])
	for m: float in moments:
		if m > _told:
			return m
	return 1.0


func _move_on(dt: float) -> void:
	_waited += dt / _seconds
	var next := _next()
	var slow := WAITS if _told == 0.0 and _first else _pace * WAITS_ON
	if _waited > (next - _told) * slow + 0.3:
		stop()
		return
	var step_on := dt / (_seconds * _pace)
	if t < _told:
		step_on = minf(maxf(step_on, CATCHES_UP * dt), _told - t)
	t = maxf(t, minf(t + step_on, minf(next + AHEAD, 1.0)))


## It is over, or was broken off.
func stop() -> void:
	if not active:
		return
	active = false
	t = -1.0
	_after = 0.0
	_let_fall()
	_send(_returns)
	_gun._show("mag", not bare)
	for piece: String in ["mag", "barrels"]:
		_gun.settle(piece, SETTLES)
	_gun._held_open = false
	if _told >= WORKED or not empty or _feed != "Magazine":
		_gun.settle("bolt", SETTLES)
	elif _gun.id in STAYS_BACK:
		_gun._held_open = true # nothing has gone in, so it stays back
	else:
		_gun.settle("bolt", SETTLES)


# Each frame. `carrier` is the left hand, or something that goes where it would: -Z along the fingers, -Y out of the palm.

func step(dt: float, carrier: Node3D) -> void:
	var before := [away, belt, hand]
	_step(dt, carrier)
	if dt > 0.0:
		_goes = [(away - before[0]) / dt, (belt - before[1]) / dt, (hand - before[2]) / dt]


func _step(dt: float, carrier: Node3D) -> void:
	_clock += dt
	if active:
		_move_on(dt)
	if not active:
		_after = move_toward(_after, 1.0, dt / 0.45)
		_tilt = move_toward(_tilt, 0.0, dt / 0.16)
		away = 0.0
		_join(dt)
		_swing(0.0, dt)
		_hang(Vector3.ZERO, Vector3.ZERO, dt)
		return
	var on := true
	match _feed:
		"Magazine": on = _magazine(carrier)
		"Tube": _tube(dt, carrier)
		_: on = _break(carrier)
	# The rig takes the hand straight from the handle to where it is wanted, which is through the gun.
	if _round_by > 0.0:
		hand.x -= _round_by * sin(PI * away) / maxf(away, 0.1)
	_join(dt)
	if _held != null and is_instance_valid(_held):
		_held.visible = shown and not _unseen
	_tilt = move_toward(_tilt, 1.0 if on else 0.0, dt / 0.12)
	var w := smoothstep(0.0, 1.0, _tilt)
	var to: Array = _wanted()
	_hang((to[0] as Vector3) * w, ((to[1] as Vector3) + (BEFORE_EYES if own_eyes else Vector3.ZERO)) * w, dt)


## The hand is wanted somewhere else, whatever it was doing.
func _send(seconds: float) -> void:
	_was = {"away": away, "belt": belt, "hand": hand, "fingers": fingers, "palm": palm, "goes": _goes}
	_joins = seconds
	_joined = 0.0 if away > 0.0 else 1.0


## From wherever it was, and however fast it went, which it loses on the way.
func _join(dt: float) -> void:
	if _joined >= 1.0:
		return
	_joined = minf(_joined + dt / _joins, 1.0)
	var k := smoothstep(0.0, 1.0, _joined)
	var coast := _joins / 3.0 * (1.0 - pow(1.0 - _joined, 3.0))
	away = lerpf(clampf(_was["away"] + _was["goes"][0] * coast, 0.0, 1.0), away, k)
	belt = lerpf(clampf(_was["belt"] + _was["goes"][1] * coast, 0.0, 1.0), belt, k)
	hand = (_was["hand"] + (_was["goes"][2] as Vector3).limit_length(3.0) * coast as Vector3).lerp(hand, k)
	fingers = (_was["fingers"] as Vector3).normalized().slerp(fingers.normalized(), k)
	palm = (_was["palm"] as Vector3).normalized().slerp(palm.normalized(), k)


## Another gun comes into the hands before they are back from loading this one.
func carry_on(from: GunLoading) -> void:
	for what: String in ["turn", "shift", "hand", "fingers", "palm", "away", "belt", "grasp", "_after", "_tilt", "_ang", "_ang_v", "_pos", "_pos_v", "_joined", "_joins", "_was", "_goes", "_clock"]:
		set(what, from.get(what))


## Lets the gun swing towards where it is wanted.
func _hang(ang: Vector3, pos: Vector3, dt: float) -> void:
	var left := dt
	while left > 0.0:
		var h := minf(left, 1.0 / 120.0)
		left -= h
		_ang_v += ((ang - _ang) * _quick * _quick - _ang_v * 2.0 * RESTS * _quick) * h
		_ang += _ang_v * h
		_pos_v += ((pos - _pos) * _quick * _quick - _pos_v * 2.0 * RESTS * _quick) * h
		_pos += _pos_v * h
	# At rest it is exactly where it was.
	var still := 0.0 if active else smoothstep(0.55, 1.0, _after)
	if still >= 1.0:
		_ang = Vector3.ZERO
		_ang_v = Vector3.ZERO
		_pos = Vector3.ZERO
		_pos_v = Vector3.ZERO
	turn = _degrees(_ang * (1.0 - still))
	shift = _pos * (1.0 - still)
	look = 0.0 if own_eyes else clampf(_tilt * (1.0 - 0.35 * belt), 0.0, 1.0)


## How the gun is wanted now, as in TURNS. One arm holds it alone for most of this, so it sags while the other hand
## is at the belt, comes up to meet what that hand brings, and gives a little wherever that hand pulls or pushes.
func _wanted() -> Array:
	var ang: Vector3 = TURNS[_way][0]
	var pos: Vector3 = TURNS[_way][1]
	if _feed == "Magazine" and empty and not _handle.is_empty() and _side != 0:
		ang = ang.lerp(TO_REACH[_side], smoothstep(IN + 0.02, WORKED - 0.08, t))
	var alone := belt * away
	ang += Vector3(-6.0, -4.0, -ang.z * 0.28) * alone
	pos += Vector3(0.015, -0.022, 0.012) * alone
	# It is never quite still in one hand.
	ang += Vector3(sin(_clock * 3.1), sin(_clock * 2.3 + 1.0), sin(_clock * 2.7 + 2.0)) * (0.9 + 0.7 * alone)
	if _feed == "Magazine":
		var pull := _bell(t, OUT - 0.05, 0.05)
		var meets := _bell(t, IN - 0.05, 0.08)
		ang += Vector3(-5.0, 0.0, -4.0) * pull + Vector3(-3.0, 3.0, ang.z * 0.16) * meets
		pos += _axis * 0.014 * pull + Vector3(0.0, -0.012, 0.0) * meets
		if empty:
			var drawn := _bell(t, WORKED - 0.02, 0.045)
			ang += Vector3(3.0, -4.0 * _side, 0.0) * drawn
			pos += Vector3(0.0, 0.0, 0.022) * drawn
	elif _feed == "Tube":
		var push := smoothstep(0.78, 0.97, t)
		pos += Vector3(0.0, 0.006, -0.008) * push
		ang += Vector3(4.0, -3.0, 0.0) * push
	else:
		ang += Vector3(7.0, 0.0, 0.0) * _bell(t, 0.11, 0.07) + Vector3(-5.0, 0.0, 0.0) * _bell(t, 0.86, 0.07)
	return [ang, pos]


## 1 at `middle`, and nothing further from it than `half`.
static func _bell(at: float, middle: float, half: float) -> float:
	return 1.0 - smoothstep(0.0, half, absf(at - middle))


func _magazine(carrier: Node3D) -> bool:
	var down := _axis * _depth
	var low := down + Vector3(-0.01, -0.03, 0.01) # a little lower and askew
	_grip(_grab)
	var at: Vector3 = _grab[0]
	if _none and t < 0.505:
		# There is none to take out, so the hand goes straight for the next.
		away = smoothstep(0.0, 0.17, t)
		belt = smoothstep(0.03, OUT + 0.06, t)
		hand = at + down
		_gun._pose("mag", _gun.in_piece("mag", down), Vector3.ZERO)
		if t > 0.485 and (_held == null or not is_instance_valid(_held)):
			_take(carrier, true)
		_unseen = true
	elif t < OUT - 0.02:
		away = smoothstep(0.0, 0.17, t)
		belt = 0.0
		hand = at
		_gun._pose("mag", Vector3.ZERO, Vector3.ZERO)
	elif t < OUT + 0.06:
		var k := smoothstep(OUT - 0.02, OUT + 0.06, t)
		away = 1.0
		hand = at + down * k
		_gun._pose("mag", _gun.in_piece("mag", down * k), Vector3.ZERO)
	elif t < IN - 0.06:
		if _held == null or not is_instance_valid(_held):
			_take(carrier)
		var gone := smoothstep(OUT + 0.06, 0.49, t)
		var back := smoothstep(0.52, IN - 0.08, t)
		away = 1.0
		belt = gone if t < 0.505 else 1.0 - back
		hand = at + down.lerp(low, gone) if t < 0.505 else at + low.lerp(down, smoothstep(IN - 0.12, IN - 0.06, t))
		_unseen = t > 0.485 and t < 0.525
	else:
		_drop_held()
		_gun._show("mag", true)
		var k := 1.0 - smoothstep(IN - 0.06, IN, t)
		away = 1.0
		belt = 0.0
		hand = at + down * k
		_gun._pose("mag", _gun.in_piece("mag", down * k), Vector3.ZERO)
		if t > IN + 0.015:
			return _finish(at)
	return true


## Back to its place, by way of the bolt when the gun was empty.
func _finish(from: Vector3) -> bool:
	if empty and _handle.is_empty():
		_gun.draw_bolt(_travel * smoothstep(IN + 0.05, WORKED - 0.02, t) * (1.0 - smoothstep(WORKED, WORKED + 0.025, t)))
	if not empty or _handle.is_empty():
		away = 1.0 - smoothstep(IN + 0.015, 0.86, t)
		return t < 0.78
	var pull := smoothstep(WORKED - 0.055, WORKED - 0.01, t) * _travel
	var goes := smoothstep(IN + 0.015, WORKED - 0.065, t)
	var at: Vector3 = _handle[0]
	# Round the outside of the gun, not through it.
	var round_it := (Vector3(-0.05, 0.0, 0.03) if _way == "pistol" else Vector3(-0.075, 0.03, -0.02)) * sin(PI * goes)
	hand = from.lerp(at, goes) + round_it + Vector3(0, 0, pull)
	fingers = (_grab[1] as Vector3).slerp(_handle[1], goes).normalized()
	palm = (_grab[2] as Vector3).slerp(_handle[2], goes).normalized()
	grasp = _grab[3] if goes < 0.5 else _handle[3]
	var stays := _gun.id in STAYS_BACK
	if t < WORKED:
		var held := maxf(pull, _travel * 0.86) if stays else pull
		_gun.draw_bolt(held, smoothstep(WORKED - 0.09, WORKED - 0.055, t))
	else:
		var shut := smoothstep(WORKED, WORKED + 0.025, t)
		_gun.draw_bolt(_travel * (1.0 - shut), 1.0 - smoothstep(WORKED + 0.025, WORKED + 0.05, t))
		away = 1.0 - smoothstep(WORKED + 0.01, 1.0, t)
	return t < WORKED + 0.03


func _tube(dt: float, carrier: Node3D) -> void:
	_swing(1.0, dt)
	fingers = Vector3(0.55, 0.45, -0.7)
	palm = Vector3(0.45, 0.72, 0.5)
	if _way == "side":
		fingers = Vector3(0.55, -0.35, -0.75)
		palm = Vector3(-0.65, -0.7, -0.25)
	elif _way == "wheel":
		# From below and behind, thumb up, so that the holder sees the round go in over it.
		fingers = Vector3(0.38, 0.45, -0.81)
		palm = Vector3(0.88, -0.25, 0.28)
	grasp = Grasp.PINCH
	var share := clampf(t, 0.0, 1.0)
	var long: float = _round[1]
	var near := _gate - _into * (long * 0.5 + 0.035)
	var pushed := _gate + _into * long * 0.45
	var gone := smoothstep(0.0, 0.38, share)
	var back := smoothstep(0.42, 0.78, share)
	var w := smoothstep(0.8, 0.98, share)
	belt = gone if share < 0.4 else 1.0 - back
	away = smoothstep(0.0, 0.2, share) if _first else 1.0
	var round_at := near.lerp(pushed, w) if share > 0.4 else pushed.lerp(near, gone)
	hand = round_at + _from_round()
	if share > 0.41 and (_held == null or not is_instance_valid(_held)):
		_bring(carrier)


func _break(carrier: Node3D) -> bool:
	var falls := smoothstep(0.13, OPENED, t) * (1.0 - smoothstep(0.87, 0.99, t))
	_gun._pose("barrels", Vector3.ZERO, Vector3(DROP * falls, 0, 0))
	var barrels := _gun.point("barrels")
	var breech := barrels.transform * _gate
	var line := barrels.transform.basis * Vector3.FORWARD
	fingers = Vector3(0.42, 0.1, -0.9)
	palm = Vector3(0.55, 0.62, 0.55)
	grasp = Grasp.PINCH
	var w := smoothstep(0.68, FILLED, t)
	var long: float = _round[1]
	var round_at := breech - line * lerpf(long * 0.5 + 0.03, -long * 0.45, w)
	hand = round_at + _from_round()
	away = smoothstep(0.27, 0.36, t) * (1.0 - smoothstep(0.77, 0.86, t))
	belt = smoothstep(0.29, 0.47, t) if t < 0.5 else 1.0 - smoothstep(0.52, 0.68, t)
	if t > 0.5 and t < FILLED and (_held == null or not is_instance_valid(_held)):
		_bring(carrier)
	elif t >= FILLED:
		_drop_held()
	return t < 0.93


func _grip(how: Array) -> void:
	fingers = how[1]
	palm = how[2]
	grasp = how[3]


## The middle of the palm from the round that is between its fingers.
func _from_round() -> Vector3:
	return -fingers.normalized() * 0.062 - palm.normalized() * 0.028


func _swing(to: float, dt: float) -> void:
	if _way != "wheel":
		return
	var was := _open
	_open = move_toward(_open, to, dt / 0.13)
	if was < 1.0 and _open == 1.0 and empty:
		_fling(5)
	var k := smoothstep(0.0, 1.0, _open)
	_gun._pose("cylinder", _gun.in_piece("cylinder", SWING * k), Vector3.ZERO)


# What the hand carries

## The magazine leaves the gun and goes with the hand.
func _take(carrier: Node3D, from_pouch := false) -> void:
	var mag := _gun.point("mag")
	if mag == null or carrier == null:
		return
	_rel = carrier.global_transform.affine_inverse() * mag.global_transform
	if from_pouch or _rel.origin.length() > 0.4: # out of reach, so where a hand would have it
		_rel = _palm().affine_inverse() * _gun.model_space(mag)
	_held = mag.duplicate(0)
	_held.visible = true
	carrier.add_child(_held)
	_held.transform = _rel
	_gun._show("mag", false)


func _bring(carrier: Node3D) -> void:
	if carrier == null:
		return
	_held = Node3D.new()
	for at in _at:
		var one := make_round(_round)
		_held.add_child(one)
		one.position = at
	carrier.add_child(_held)
	_light(_held)
	# Lying the way it goes in, between the fingers.
	var line := _into
	if _feed == "Break":
		line = Basis.from_euler(Vector3(deg_to_rad(DROP), 0, 0)) * Vector3.FORWARD
	var here := _palm()
	here.origin = _from_round()
	_held.transform = here.affine_inverse() * Transform3D(Basis.looking_at(line, Vector3.UP), Vector3.ZERO)


## The palm in the gun's space, as the carrier's axes have it.
func _palm() -> Transform3D:
	return Transform3D(hand_basis(fingers, palm), hand)


static func hand_basis(along: Vector3, out: Vector3) -> Basis:
	var z := -along.normalized()
	var y := -(out - out.project(z)).normalized()
	return Basis(y.cross(z), y, z)


func _drop_held() -> void:
	if _held != null and is_instance_valid(_held):
		_held.queue_free()
	_held = null


## A round with its nose to -Z, its middle at the origin.
static func make_round(of: Array) -> Node3D:
	var out := Node3D.new()
	var wide: float = of[0]
	var long: float = of[1]
	var brass := StandardMaterial3D.new()
	brass.albedo_color = Color("b08443")
	brass.metallic = 0.9
	brass.roughness = 0.35
	var case := StandardMaterial3D.new()
	case.albedo_color = Color(of[2])
	case.roughness = 0.5
	case.metallic = 0.85 if wide < 0.008 else 0.0
	var add := func(radius: float, top: float, length: float, z: float, look: Material) -> void:
		var mesh := CylinderMesh.new()
		mesh.bottom_radius = radius
		mesh.top_radius = top
		mesh.height = length
		mesh.radial_segments = 14
		mesh.rings = 1
		var one := MeshInstance3D.new()
		one.mesh = mesh
		one.material_override = look
		one.rotation.x = -PI / 2
		one.position.z = z
		out.add_child(one)
	add.call(wide, wide, long * 0.22, long * 0.39, brass)
	add.call(wide * 1.1, wide * 1.1, 0.0016, long * 0.5, brass)
	add.call(wide * 0.96, wide * 0.96, long * 0.6, -long * 0.02, case)
	add.call(wide * 0.94, wide * (0.55 if wide != 0.0095 else 0.86), long * 0.2, -long * 0.41, case)
	return out


# Empty cases that come out of a gun when it is opened, and what a hand lets go of

class Loose:
	extends Node3D
	var goes := Vector3.ZERO
	var spin := Vector3.ZERO
	var left := 1.1

	func _process(dt: float) -> void:
		left -= dt
		if left <= 0.0:
			queue_free()
			return
		goes += Vector3.DOWN * 9.8 * dt
		global_position += goes * dt
		if spin != Vector3.ZERO:
			global_rotate(spin.normalized(), spin.length() * dt)


func _fling(many: int) -> void:
	if _round.is_empty() or not _gun.is_inside_tree():
		return
	for i in many:
		var from := _gate
		if _feed == "Break":
			from = _gun.point("barrels").transform * (_gate + _at[i % _at.size()])
		else:
			from += Vector3(0.012 * cos(i * TAU / 5), 0.012 * sin(i * TAU / 5) - 0.01, 0.0)
		var out := _gun.global_transform.basis.orthonormalized() * Vector3(randf_range(0.15, 0.5), randf_range(0.3, 0.7), randf_range(0.5, 0.9))
		_loose(make_round(_round), _gun.global_transform * Transform3D(Basis.IDENTITY, from), out)


## Beside the gun and not under it, because the gun may be put away first.
func _loose(what: Node3D, from: Transform3D, goes: Vector3) -> void:
	var one := Loose.new()
	one.top_level = true
	one.goes = goes
	one.spin = Vector3(randf_range(-9, 9), randf_range(-4, 4), randf_range(-9, 9)) * minf(1.0, goes.length() * 2.0)
	_gun.get_parent().add_child(one)
	one.global_transform = from
	if what.get_parent() != null:
		what.reparent(one)
	else:
		one.add_child(what)
	_light(what)


## Broken off with something in the hand, which cannot be gone the next moment.
func _let_fall() -> void:
	if _held != null and is_instance_valid(_held) and _held.is_inside_tree() and _held.visible and _gun.is_inside_tree():
		_loose(_held, _held.global_transform.orthonormalized(), Vector3.ZERO)
		_held = null
	_drop_held()


## The same lamps shine on it as on the gun.
func _light(what: Node3D) -> void:
	var skin := _gun.find_children("*", "MeshInstance3D", true, false)
	if skin.is_empty():
		return
	for m: MeshInstance3D in ([what] if what is MeshInstance3D else []) + what.find_children("*", "MeshInstance3D", true, false):
		m.layers = skin[0].layers


# Measuring

func _points(piece: String) -> PackedVector3Array:
	var out := PackedVector3Array()
	var node := _gun.point(piece)
	if node == null:
		return out
	for m: MeshInstance3D in ([node] if node is MeshInstance3D else []) + node.find_children("*", "MeshInstance3D", true, false):
		if m.mesh == null: # what a drum was put in place of
			continue
		var at := _gun.model_space(m)
		for s in m.mesh.get_surface_count():
			for p: Vector3 in m.mesh.surface_get_arrays(s)[Mesh.ARRAY_VERTEX]:
				out.append(at * p)
	return out


static func _box(points: PackedVector3Array) -> AABB:
	if points.is_empty():
		return AABB()
	var box := AABB(points[0], Vector3.ZERO)
	for p in points:
		box = box.expand(p)
	return box


## The underside of the gun's body this far along it.
func _under(z: float) -> float:
	var low := 1.0
	for p in _points("body"):
		if absf(p.z - z) < 0.03 and absf(p.x) < 0.012:
			low = minf(low, p.y)
	return low if low < 1.0 else 0.0


static func _degrees(d: Vector3) -> Quaternion:
	return Quaternion.from_euler(d * PI / 180.0)
