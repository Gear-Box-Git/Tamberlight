extends SceneTree
## godot --headless --path client -s res://animals/tests/run.gd
## Add `-- cave_crab` to run only some. Plays every animal the way the game does, blends included, and measures what moves.

const DT := 1.0 / 60.0

## Acts that start from standing, or are left at once.
const FREE: Array[String] = ["Stand", "Alert", "Call", "Threat", "Attack", "Feed", "Vent", "Shake", "Hurt"]
## Poses with their own way in and out, in the order the server plays them.
const CHAINS: Array[Array] = [
	["GrazeStart", "Graze", "GrazeStop"],
	["LieDown", "Rest", "GetUp"],
	["Tuck", "Tucked", "Untuck"],
	["DrinkStart", "Drink", "DrinkStop"],
]

var faults: Array[String] = []
var checked := 0


func _initialize() -> void:
	_check("unknown kinds are refused", Animal.build("dragon") == null)
	await process_frame  # nothing animates before the tree is running
	var only := OS.get_cmdline_user_args()
	for kind in Animal.KINDS:
		if only and kind not in only:
			continue
		# The same chances each time: now and then one kept its head still for half a minute, or two were born alike.
		seed(7)
		var a := Animal.build(kind)
		root.add_child(a)
		a.set_process(false)
		_gaits(a)
		_changes(a)
		_cues(a)
		_steering(a)
		_steps_over(a)
		_again(a)
		_alive(a)
		a.free()
	for f in faults.slice(0, 60):
		printerr("FAULT ", f)
	print("animals: %d checks, %d faults" % [checked, faults.size()])
	quit(1 if faults else 0)


func _check(what: String, fine: bool) -> void:
	checked += 1
	if not fine:
		faults.append(what)


func _has(a: Animal, act: String) -> bool:
	return act == "Stand" or a._clip_for(act) != "idle"


## Each gait at three speeds, straight and turning: right clip, forwards, and planted feet still.
func _gaits(a: Animal) -> void:
	for gait: String in a._groups:
		var clip: Dictionary = a._clips[gait]
		if not clip.has("cycle"):
			continue
		var most: float = a._groups[gait]["turn"]
		for pace: float in [0.8, 1.0, 1.2]:
			for lean: float in [-1.0, -0.5, 0.0, 0.5, 1.0]:
				if lean != 0.0 and most == 0.0:
					continue
				var act := "Stalk" if gait == "stalk" else "Snap" if gait == "run_bite" else "Go"
				var s := {"act": act, "act_for": 0.0, "speed": clip["speed"] * pace, "slip": clip["side"] * pace,
						"turn": (most * lean if most else clip["turn"]) * pace}
				a.show_state({"act": "Stand", "act_for": 0.0, "speed": 0.0, "slip": 0.0, "turn": 0.0})
				_run(a, 0.5)
				a.show_state(s)
				_run(a, 0.5 + a._blend + clip["seconds"] / pace)  # by then every foot has come over to the new gait
				var name := "%s %s x%.1f lean %.1f" % [a.kind, gait, pace, lean]
				_check(name + ": plays " + a.playing, a.playing == gait)
				_check(name + ": runs backwards", a._rate > 0.0)
				var was := _bones(a)
				_run(a, clip["seconds"] * 0.25)
				_check(name + ": does not move", _apart(was, _bones(a)) > 0.01 * a.size)
				_feet(a, name, clip, s)


func _feet(a: Animal, name: String, clip: Dictionary, s: Dictionary) -> void:
	var feet: Dictionary = clip.get("contacts", {})
	var worst := 0.0
	var drop := 0.0
	var last := {}
	for i in int(clip["seconds"] / a._rate / DT) + 2:
		a.advance(DT)
		for foot: String in feet:
			var from: float = feet[foot]["down"]
			var share := fposmod(feet[foot]["up"] - from, 1.0)
			var into := fposmod(a._phase - from, 1.0)
			var at := a.foot_at(foot)
			# leave out the frame that lands and the frame that lifts, and the clip's own last key
			var edge: float = DT * (a._rate + 1.0) / clip["seconds"]
			if into > edge and into < share - edge:
				if last.has(foot):
					# How the ground under this foot moves past an animal that stands at the origin.
					var ground := Vector3(-s["slip"], 0, s["speed"]) - Vector3(0, s["turn"], 0).cross(at)
					worst = maxf(worst, ((at - last[foot]) / DT - ground).length())
				drop = maxf(drop, absf(at.y))
				last[foot] = at
			else:
				last.erase(foot)
	var speed := maxf(maxf(absf(s["speed"]), absf(s["slip"])), absf(s["turn"]) * a.size * 0.4)
	_check("%s: feet slide %.2f m/s" % [name, worst], worst <= maxf(0.1, speed * 0.1))
	_check("%s: feet %.3f m off the ground" % [name, drop], drop <= 0.015 + 0.004 * a.size)


## Every change the server can ask for, asked at the start, middle and end of what plays now.
func _changes(a: Animal) -> void:
	var states: Array[Dictionary] = []
	for act in FREE:
		if _has(a, act):
			states.append(_still(act))
	var moves: Array[Dictionary] = []
	for gait: String in a._groups:
		var c: Dictionary = a._clips[gait]
		if c.has("cycle"):
			moves.append({"act": "Stalk" if gait == "stalk" else "Snap" if gait == "run_bite" else "Go",
					"act_for": 0.0, "speed": c["speed"], "slip": c["side"], "turn": c["turn"]})
	states.append_array(moves)
	for from in states:
		for to in states:
			if from != to:
				_change(a, from, to)
		_change(a, from, _still("Dead"))
	for chain in CHAINS:
		if _has(a, chain[0]):
			_change(a, _still("Stand"), _still(chain[0]))
			_change(a, _still(chain[0]), _still(chain[1]), [1.0])
			_change(a, _still(chain[1]), _still(chain[2]))
			_change(a, _still(chain[2]), _still("Stand"), [1.0])


func _still(act: String) -> Dictionary:
	return {"act": act, "act_for": 0.0, "speed": 0.0, "slip": 0.0, "turn": 0.0}


func _change(a: Animal, from: Dictionary, to: Dictionary, moments := [0.0, 0.5, 1.0]) -> void:
	for moment: float in moments:
		a.show_state(_still("Stand"))
		_run(a, 0.4)
		a.show_state(from)
		a.advance(DT)
		var length: float = a._clips[a.playing]["seconds"]
		_run(a, maxf(length * moment, 0.0 if moment == 0.0 else 0.3))
		var before := _bones(a)
		a.advance(DT)
		var start := _bones(a)
		var step := _apart(before, start)
		a.show_state(to)
		var jump := 0.0
		var steps: Array[float] = []
		for i in 24:
			a.advance(DT)
			var now := _bones(a)
			jump = _apart(start, now)
			steps.append(jump)
			start = now
		steps.append(step)
		# A cut shows as one frame far quicker than the frames round it.
		var worst := steps.slice(0, 16).max() as float
		var limit := maxf(0.05 * a.size, 4.0 * DT) + 1.6 * maxf(steps[22], step)
		_check("%s %s > %s at %.1f: jumps %.3f m, limit %.3f" % [a.kind, from["act"], to["act"], moment, worst, limit], worst <= limit)


func _cues(a: Animal) -> void:
	var heard: Array[String] = []
	var steps := [0]
	a.cue.connect(func(what: String) -> void: heard.append(what))
	a.stepped.connect(func(_foot: String, _at: Vector3) -> void: steps[0] += 1)
	for act: String in ["Threat", "Call", "Attack"]:
		if not _has(a, act):
			continue
		a.show_state(_still("Stand"))
		_run(a, 0.5)
		heard.clear()
		a.show_state(_still(act))
		var clip: Dictionary = a._clips[a._clip_for(act)]
		_run(a, clip["seconds"] + 0.1)
		var want: Array[String] = []
		for e: Array in clip["events"]:
			want.append(e[0])
		_check("%s %s says %s, should say %s" % [a.kind, act, heard, want], heard == want)
	var walk: Dictionary = a._clips.get("walk", {})
	if walk:
		a.show_state(_still("Stand"))
		_run(a, 0.5)
		a.show_state({"act": "Go", "speed": walk["speed"]} if walk["speed"] else {})
		steps[0] = 0
		_run(a, walk["seconds"] * 2.0)
		var feet: int = walk["contacts"].size() * 2
		_check("%s: %d footfalls in two steps, should be %d" % [a.kind, steps[0], feet], absi(steps[0] - feet) <= 1)


## The server steers in short pushes, one update long. No leg may be thrown by one, nor twitch.
func _steering(a: Animal) -> void:
	for gait: String in a._groups:
		var most: float = a._groups[gait]["turn"]
		if most == 0.0 or not a._clips[gait].has("cycle"):
			continue
		var s := _still("Stalk" if gait == "stalk" else "Go")
		s["speed"] = a._clips[gait]["speed"]
		s["slip"] = a._clips[gait]["side"]
		var quickest := [0.0, 0.0, 0.0]
		for part in 3:
			# straight, then the change to turning, then settled into the turn
			a.show_state(_still("Stand") if part == 0 else {})
			_run(a, 0.5 if part == 0 else 0.0)
			s["turn"] = 0.0 if part == 0 else most
			a.show_state(s)
			_run(a, 0.5 if part == 0 else 0.0)
			var was := _bones(a)
			for i in int(a._clips[gait]["seconds"] / DT) if part != 1 else int(2.5 * a._blend / DT):
				a.advance(DT)
				var now := _bones(a)
				quickest[part] = maxf(quickest[part], _apart(was, now))
				was = now
		var limit := 1.3 * maxf(quickest[0], quickest[2]) + 0.005 * a.size
		_check("%s %s: starting to turn throws a joint %.3f m in a frame, limit %.3f" % [a.kind, gait, quickest[1], limit], quickest[1] <= limit)
	if not a._clips.has("turn_left"):
		return
	var turn: float = a._clips["turn_left"]["turn"]
	# on the spot, steering by fits and starts
	a.show_state(_still("Stand"))
	_run(a, 1.0)
	var was := a.playing
	var changes := 0
	for i in 40:
		var s := _still("Go")
		s["turn"] = minf(0.075, turn) if i % 2 == 0 else 0.0
		a.show_state(s)
		for frame in 4:
			a.advance(DT)
			if a.playing != was:
				changes += 1
				was = a.playing
	_check("%s: changes clip %d times while nudging round" % [a.kind, changes], changes <= 1)
	# barely under way and turning hard, as when a big body starts off
	if not a._clips.has("walk") or not a._clips["walk"]["speed"]:
		return
	a.show_state(_still("Stand"))
	_run(a, 1.0)
	var off := _still("Go")
	off["speed"] = a._clips["walk"]["speed"] * 0.05
	off["turn"] = turn
	a.show_state(off)
	_run(a, 0.5)
	_check("%s: starting off in a hard turn plays %s" % [a.kind, a.playing], a.playing == "turn_left")
	off["speed"] = a._clips["walk"]["speed"]
	off["turn"] = 0.0
	a.show_state(off)
	_run(a, 0.5)
	_check("%s: once under way it plays %s" % [a.kind, a.playing], a.playing == "walk")


## As one gait gives way to another, or to standing, no foot is dragged over the ground: it stays, or it steps.
func _steps_over(a: Animal) -> void:
	var moves := {"idle": _still("Stand")}
	for gait: String in a._groups:
		var c: Dictionary = a._clips[gait]
		if c.has("cycle") and c.has("contacts"):
			moves[gait] = {"act": "Stalk" if gait == "stalk" else "Snap" if gait == "run_bite" else "Go",
					"act_for": 0.0, "speed": c["speed"], "slip": c["side"], "turn": c["turn"]}
	for from: String in moves:
		for to: String in moves:
			if from == to or not a._clips[to].has("contacts"):
				continue
			var worst := 0.0
			for moment: float in [0.0, 0.35, 0.7]:
				a.show_state(moves[from])
				_run(a, 1.5 + moment * a._clips[from]["seconds"])
				a.show_state(moves[to])
				var last := {}
				var dragged := {}
				for i in int(a._blend * 2.0 / DT):
					a.advance(DT)
					var clip: Dictionary = a._clips[a.playing]
					for foot: String in clip["contacts"]:
						var at := a.foot_at(foot)
						if at.y > minf(0.03, 0.008 * a.size) or not a._stands(clip, foot, a._phase - 0.05) or not a._stands(clip, foot, a._phase + 0.05):  # not as it lands or lifts
							last.erase(foot)
							dragged.erase(foot)
							continue
						if last.has(foot):
							var ground := Vector3(-moves[to]["slip"], 0, moves[to]["speed"]) - Vector3(0, moves[to]["turn"], 0).cross(at)
							var slid: Vector3 = at - last[foot] - ground * DT
							slid.y = 0
							dragged[foot] = dragged.get(foot, Vector3.ZERO) + slid
							worst = maxf(worst, dragged[foot].length())
						last[foot] = at
			_check("%s %s > %s: drags a foot %.2f m" % [a.kind, from, to, worst], worst < minf(0.1 * a.size, 0.3))


## An act that ends and starts again between two frames is played again.
func _again(a: Animal) -> void:
	if not _has(a, "Attack"):
		return
	var heard: Array[String] = []
	var hear := func(what: String) -> void: heard.append(what)
	a.cue.connect(hear)
	a.show_state(_still("Stand"))
	_run(a, 0.5)
	a.show_state(_still("Attack"))
	_run(a, a._clips[a.playing]["seconds"] + 0.3)
	a.show_state({"act": "Stand", "act_for": 0.0})
	a.show_state({"act": "Attack", "act_for": 0.0})
	_run(a, a._clips[a.playing]["seconds"] + 0.1)
	_check("%s attacking twice says %s" % [a.kind, heard], heard.count("hit") == 2)
	a.cue.disconnect(hear)


func _run(a: Animal, seconds: float) -> void:
	for i in int(round(seconds / DT)):
		a.advance(DT)


func _bones(a: Animal) -> PackedVector3Array:
	var out := PackedVector3Array()
	for b in a.skeleton.get_bone_count():
		out.append(a.skeleton.get_bone_global_pose(b).origin)
	return out


func _apart(x: PackedVector3Array, y: PackedVector3Array) -> float:
	var most := 0.0
	for i in x.size():
		most = maxf(most, x[i].distance_to(y[i]))
	return most


## Two that stand side by side each do it in their own way, and the head comes round smoothly where there is a neck for it.
func _alive(a: Animal) -> void:
	var b := Animal.build(a.kind)
	root.add_child(b)
	b.set_process(false)
	for x: Animal in [a, b]:
		x.show_state(_still("Stand"))
		_run(x, 3.0)
	var apart := 0.0
	for i in 60:
		_run(a, 0.1)
		_run(b, 0.1)
		apart = maxf(apart, _apart(_bones(a), _bones(b)))
	_check("%s: two of them move as one, %.4f" % [a.kind, apart], apart > 0.004 * a.size)
	if not a._neck.is_empty():
		var far := 0.0
		var jump := 0.0
		var was := a._look
		var speed := 0.0
		for i in 1800:
			a.advance(DT)
			far = maxf(far, absf(a._look))
			if i > 1:
				jump = maxf(jump, absf(a._look - was - speed))
			speed = a._look - was
			was = a._look
		_check("%s: the head only comes round %.2f" % [a.kind, far], far > 0.25)
		_check("%s: the head jerks by %.4f" % [a.kind, jump], jump < 0.01)
	b.free()
