class_name Animal
extends Node3D
## One animal on screen. The server says what it is doing; this picks, blends and paces the clips.
##
## Speed is never guessed: a gait plays exactly as fast as the body really moves, so feet stay put,
## and it never plays backwards.

## Something in the clip happened: "voice", "hit", "gas". For sound and dust.
signal cue(what: String)
## A foot came down. `at` is in this node's space.
signal stepped(foot: String, at: Vector3)

const KINDS: Array[String] = ["dune_grazer", "pack_hunter", "cave_crab", "ice_eel", "gas_drifter", "sill_giant"]
const FOLDER := "res://assets/animals/"

## Acts that move the body. The rest hold still and play one clip.
const MOVING: Array[String] = ["Go", "Stalk", "Snap"]

## Seconds a blink takes.
const BLINK := 0.22
## Seconds over which the legs take in the server's turning. It steers in pushes of a single update.
const STEER := 0.1
## How far a neck brings the head round, in radians: to look about while standing, and on the move. Not every kind has one.
const LOOKS := {"dune_grazer": [0.75, 0.3], "pack_hunter": [0.65, 0.3]}

## How much further than half its step a foot may be left behind before it has to come along, as a share of the body.
const REACH := 0.3
## A foot that has to step somewhere else goes up by this share of the way there.
const STEP_UP := 0.3

static var _skins: Dictionary[String, ShaderMaterial] = {}

var kind := ""
## Metres along the body.
var size := 1.0
var skeleton: Skeleton3D

## What plays now: a clip, or a gait together with its left and right turning versions.
var playing := ""

var _clips: Dictionary
var _groups: Dictionary[String, Dictionary] = {}
var _tree: AnimationTree
var _switch: AnimationNodeTransition
var _phase := 0.0
var _turns: Array[Quaternion] = []
var _places: Array[Vector3] = []
var _eased := 0.0
## Feet on their way from where the last clip had them to where this one wants them, by name.
var _feet: Dictionary[String, Foot] = {}
## The bones of each leg that move a foot, from the foot up, and not the foot itself.
var _legs: Dictionary[String, PackedInt32Array] = {}
## Seconds one clip takes to give way to the next. Big bodies need longer.
var _blend := 0.2
var _rate := 1.0
## The turning the legs show, rad/s, and how far the gait leans into it, -1 to 1. NAN: take it at once.
var _turn := 0.0
var _lean := NAN
var _act := ""
## The server has named an act since the last frame drawn.
var _told := false
var _state := {"act": "Stand", "act_for": 0.0, "speed": 0.0, "slip": 0.0, "climb": 0.0, "turn": 0.0}
var _skin: MeshInstance3D
var _lids := 0.0
var _next_blink := 1.0
var _next_glance := 1.0
var _glance := Vector2.ZERO
var _glance_to := Vector2.ZERO
var _neck := PackedInt32Array()
## How the neck is held by the clip alone.
var _held: Array[Quaternion] = []
var _look := 0.0
var _look_speed := 0.0
var _look_to := 0.0
var _next_look := 0.0
## Each one breathes at its own pace, so a herd never moves as one.
var _own := 1.0
var _owed := 0.0
var _skip := 0


## One foot during a change of clip. It stays where it stands on the ground until the new clip lifts it, or until it is
## its turn to step; then it goes to where the new clip has it.
class Foot:
	var at := Vector3.ZERO ## in the animal's space
	var stands := false
	var waits := 0.0 ## seconds until it steps by itself
	var gone := 0.0 ## seconds since it left
	var takes := 0.0 ## 0 until it is sent
	var off := Vector3.ZERO ## from where the clip has it, when it left
	var lifts := 0.0


## The model for a kind, or null if there is no such animal.
static func build(which: String) -> Animal:
	if which not in KINDS:
		return null
	var a := Animal.new()
	a.kind = which
	a._load()
	return a


## Hand over the server's `Visible`: act, act_for, speed, slip, climb, turn. Missing fields keep their value.
func show_state(state: Dictionary) -> void:
	# An act may end and begin again between two frames, most of all on one drawn now and then.
	_told = _told or state.has("act")
	for key: String in _state:
		if state.has(key):
			_state[key] = state[key]


## At its fastest gait.
func is_running() -> bool:
	return playing.begins_with("run") or playing == "flee" or playing == "dash"


func _load() -> void:
	name = kind
	var about: Dictionary = (load(FOLDER + kind + ".json") as JSON).data
	size = about["size"]
	_blend = clampf(0.22 * sqrt(size), 0.22, 1.2)
	_clips = about["clips"]
	var model: Node3D = (load(FOLDER + kind + ".glb") as PackedScene).instantiate()
	add_child(model)
	skeleton = model.find_children("*", "Skeleton3D", true, false)[0]
	var player: AnimationPlayer = model.find_children("*", "AnimationPlayer", true, false)[0]
	for clip: String in _clips:
		player.get_animation(clip).loop_mode = Animation.LOOP_LINEAR if _clips[clip]["loop"] else Animation.LOOP_NONE
	_dress(model, about["look"])
	_own = randf_range(0.9, 1.12)
	if LOOKS.has(kind):
		for bone in skeleton.get_bone_count():
			if skeleton.get_bone_name(bone).begins_with("neck") or skeleton.get_bone_name(bone) == "head":
				_neck.append(bone)

	for clip: String in _clips:
		var c: Dictionary = _clips[clip]
		if c.has("cycle") and _clips.has(clip + "_left") and c["turn"] == 0.0:
			_groups[clip] = {"clips": [clip + "_right", clip, clip + "_left"], "turn": _clips[clip + "_left"]["turn"]}
	for clip: String in _clips:
		if not _groups.values().any(func(g: Dictionary) -> bool: return clip in g["clips"]):
			_groups[clip] = {"clips": [clip], "turn": 0.0}

	var root := AnimationNodeBlendTree.new()
	_switch = AnimationNodeTransition.new()
	_switch.allow_transition_to_self = true
	for g: String in _groups:
		_switch.add_input(g)
	root.add_node("act", _switch)
	var i := 0
	for g: String in _groups:
		root.add_node(g, _source(_groups[g]["clips"]))
		root.add_node(g + "_pace", AnimationNodeTimeScale.new())
		root.add_node(g + "_at", AnimationNodeTimeSeek.new())
		root.connect_node(g + "_pace", 0, g)
		root.connect_node(g + "_at", 0, g + "_pace")
		root.connect_node("act", i, g + "_at")
		i += 1
	root.connect_node("output", 0, "act")
	_tree = AnimationTree.new()
	_tree.tree_root = root
	_tree.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	model.add_child(_tree)
	_tree.anim_player = _tree.get_path_to(player)
	_tree.active = true


func _source(clips: Array) -> AnimationRootNode:
	if clips.size() == 1:
		var one := AnimationNodeAnimation.new()
		one.animation = clips[0]
		return one
	var lean := AnimationNodeBlendSpace1D.new()
	lean.sync = true
	for i in clips.size():
		var a := AnimationNodeAnimation.new()
		a.animation = clips[i]
		lean.add_blend_point(a, i - 1.0, -1, clips[i])
	return lean


## Gives the model the skin shader, with the kind's own numbers from the "look" in its .json.
func _dress(model: Node3D, look: Dictionary) -> void:
	_skin = model.find_children("*", "MeshInstance3D", true, false)[0]
	if not _skins.has(kind):
		var from: BaseMaterial3D = _skin.mesh.surface_get_material(0)
		var paint := ShaderMaterial.new()
		paint.shader = preload("res://animals/skin.gdshader")
		paint.set_shader_parameter("paint", from.albedo_texture)
		paint.set_shader_parameter("relief", from.normal_texture)
		paint.set_shader_parameter("rough_shade", from.ao_texture)
		if from.emission_enabled:
			paint.set_shader_parameter("glow", from.emission_texture)
		paint.set_shader_parameter("grain", load("res://animals/grain/%s.png" % look["grain"]))
		for key: String in look:
			var v: Variant = look[key]
			if key == "pupil":
				v = Vector2(v[0], v[1])
			elif v is String and key != "grain":
				v = Color(v)
			if key != "grain":
				paint.set_shader_parameter(key, v)
		_skins[kind] = paint
	_skin.set_surface_override_material(0, _skins[kind])
	_next_blink = randf_range(0.5, 5.0)


## Eyes that look about and blink. The dead do neither; the resting keep them half shut.
func _live(dt: float) -> void:
	_next_blink -= dt
	if _next_blink < -BLINK:
		_next_blink = randf_range(1.5, 7.0)
	_next_glance -= dt
	if _next_glance < 0.0:
		_next_glance = randf_range(0.4, 3.0)
		_glance_to = Vector2(randf_range(-0.16, 0.16), randf_range(-0.06, 0.06))
	var rest := 0.55 if _act == "Dead" else 0.45 if _act == "Rest" else 0.0
	var blink := sin(PI * clampf(-_next_blink / BLINK, 0.0, 1.0)) if _act != "Dead" else 0.0
	_lids = move_toward(_lids, rest, dt * 0.8)
	if _act != "Dead":
		_glance = _glance.move_toward(_glance_to, dt * 2.5)
	_skin.set_instance_shader_parameter("shut", maxf(_lids, blink))
	_skin.set_instance_shader_parameter("gaze", _glance)


## The head goes round to look at one thing and another, and into a turn before the body does.
func _look_about(dt: float) -> void:
	var standing: bool = playing == "idle" and _act == "Stand"
	_next_look -= dt
	if _next_look < 0.0:
		_next_look = randf_range(1.5, 6.0)
		_look_to = randf_range(-1.0, 1.0) if randf() < 0.7 else 0.0
	var want := 0.0
	if standing:
		want = _look_to * LOOKS[kind][0]
	elif _act in MOVING and playing != "run_bite":
		want = clampf(_state["turn"] * 0.5, -1.0, 1.0) * LOOKS[kind][1]
	# A spring that only just does not overshoot.
	for i in ceili(dt * 60.0):
		var part := dt / ceilf(dt * 60.0)
		_look_speed += ((want - _look) * 16.0 - _look_speed * 7.4) * part
		_look += _look_speed * part
	for b in _neck:
		var above := skeleton.get_bone_global_pose(skeleton.get_bone_parent(b)).basis.get_rotation_quaternion()
		var held := skeleton.get_bone_pose_rotation(b)
		_held.append(held)
		skeleton.set_bone_pose_rotation(b, above.inverse() * Quaternion(Vector3.UP, _look / _neck.size()) * above * held)


func _process(dt: float) -> void:
	# Far animals are animated less often, and those behind the camera hardly at all.
	_owed += dt
	_skip -= 1
	if _skip > 0:
		return
	var camera := get_viewport().get_camera_3d()
	var far := camera.global_position.distance_to(global_position) / size if camera else 0.0
	_skip = 1 if far < 40.0 else 2 if far < 90.0 else 4
	if camera and far > 3.0 and camera.is_position_behind(global_position):
		_skip = 5
	advance(_owed)
	_owed = 0.0


## Moves the animation on by `dt` seconds.
func advance(dt: float) -> void:
	var act: String = _state["act"]
	for i in _held.size():
		skeleton.set_bone_pose_rotation(_neck[i], _held[i])
	_held.clear()
	_turn = lerpf(_turn, _state["turn"], 1.0 - exp(-dt / STEER)) if playing != "" else float(_state["turn"])
	var next := _pick(act)
	var again: bool = _told and playing != "" and not _clips[next]["loop"] and float(_state["act_for"]) < _phase * float(_clips[next]["seconds"]) - 0.2
	_told = false
	if next != playing or (act != _act or again) and act not in MOVING:
		_change(next, act)
		_act = act
		_set_pace()
		# A jump to a moment uses up this frame, so aim for where the frame ends.
		var c: Dictionary = _clips[playing]
		var to := _phase + dt * _rate / float(c["seconds"])
		_tree["parameters/%s_at/seek_request" % playing] = (fposmod(to, 1.0) if c["loop"] else minf(to, 1.0)) * c["seconds"]
	_act = act
	_set_pace(dt)
	_tree.advance(dt)
	var clean := _feet_now()
	_ease_in(dt)
	_step_over(clean, dt)
	if not _neck.is_empty():
		_look_about(dt)
	_tell(dt)
	_live(dt)


func _pick(act: String) -> String:
	var speed: float = absf(_state["speed"])
	var side: float = _state["slip"]
	if act == "Snap" and _clips.has("run_bite"):
		return "run_bite"
	if act not in MOVING and act != "Stand":
		return _clip_for(act)
	var way := "turn_left" if _turn > 0.0 else "turn_right"
	var go := maxf(speed, absf(side))
	if go > 0.02:
		var gait := _nearest(go, "side", signf(side), act) if absf(side) > speed else _nearest(go, "speed", 1.0, act)
		# Hardly under way and turning hard, as a big body starting off: the gait cannot show that turn, and the feet would be swept round.
		if _clips.has(way) and gait != "idle" and (playing == way or playing == "" or not _clips[playing].has("cycle")):
			var own: float = maxf(_clips[gait]["speed"], absf(_clips[gait]["side"]))
			var unshown := maxf(0.0, absf(_turn) - float(_groups[gait]["turn"]) * go / own) * 0.4 * size
			if go < unshown * (1.3 if playing == way else 1.0):
				return way
		return gait
	# Turning on the spot starts only for a real turn and ends only when it has died away, so the legs do not twitch.
	if _clips.has(way):
		var least := minf(0.04, absf(_clips[way]["turn"]) * 0.5)
		if absf(_turn) > (least * 0.4 if playing == way else least):
			return way
	return "idle"


func _clip_for(act: String) -> String:
	if act == "Attack":
		for clip: String in ["bite", "pinch", "strike"]:
			if _clips.has(clip):
				return clip
	var clip: String = "collapse" if act == "Dead" else act.to_snake_case()
	return clip if _clips.has(clip) else "idle"


## The gait made for the speed closest to this one. The gait in use is kept a little longer, so it never flickers.
func _nearest(speed: float, field: String, way: float, act: String) -> String:
	var best := "idle"
	var least := INF
	for g: String in _groups:
		var own: float = _clips[g][field] * way
		if own <= 0.0 or g == "run_bite" or (g == "stalk") != (act == "Stalk" and _clips.has("stalk")):
			continue
		var off := absf(log(speed / own)) - (0.12 if g == playing else 0.0)
		if off < least:
			least = off
			best = g
	return best


func _change(next: String, act: String) -> void:
	var length: float = _clips[next]["seconds"]
	var was_gait: bool = playing != "" and _clips[playing].has("cycle")
	if _clips[next].has("cycle"):
		# Gaits all start on the same foot, so changing gait keeps the step.
		if not was_gait:
			_phase = 0.0
	elif act != "Stand" and act not in MOVING:
		var into: float = _state["act_for"]
		_phase = fposmod(into / length, 1.0) if _clips[next]["loop"] else clampf(into / length, 0.0, 1.0)
	else:
		_phase = randf()
	# The crossfade covers whatever is different about the new clip, so it starts as the server has it.
	if not was_gait:
		_turn = _state["turn"]
	_lean = NAN
	if playing != "":
		_keep_pose()
		_keep_feet(next)
	_tree["parameters/act/transition_request"] = next
	playing = next


## Remembers how the body is held now, so the new clip can take over from exactly there,
## even when the last change has not finished yet.
func _keep_pose() -> void:
	_turns.clear()
	_places.clear()
	for b in skeleton.get_bone_count():
		_turns.append(skeleton.get_bone_pose_rotation(b))
		_places.append(skeleton.get_bone_pose_position(b))
	_eased = 0.0


func _ease_in(dt: float) -> void:
	if _eased >= _blend or _turns.is_empty():
		return
	if _eased == 0.0:
		# From here on these hold the difference between the old pose and the new clip.
		for b in skeleton.get_bone_count():
			_turns[b] = _turns[b] * skeleton.get_bone_pose_rotation(b).inverse()
			_places[b] -= skeleton.get_bone_pose_position(b)
	_eased += dt
	var left := 1.0 - smoothstep(0.0, _blend, _eased)
	for b in skeleton.get_bone_count():
		skeleton.set_bone_pose_rotation(b, Quaternion.IDENTITY.slerp(_turns[b], left) * skeleton.get_bone_pose_rotation(b))
		skeleton.set_bone_pose_position(b, skeleton.get_bone_pose_position(b) + _places[b] * left)


## Whether the clip has this foot on the ground at a moment, 0 to 1.
func _stands(clip: Dictionary, foot: String, moment: float) -> bool:
	var c: Dictionary = clip["contacts"][foot]
	return not c.has("up") or fposmod(moment - c["down"], 1.0) < fposmod(c["up"] - c["down"], 1.0)


## Where the feet are as another clip takes over, and which of them stand.
func _keep_feet(next: String) -> void:
	var was: Dictionary = _clips[playing].get("contacts", {})
	var will: Dictionary = _clips[next].get("contacts", {})
	var feet: Dictionary[String, Foot] = {}
	var turn := 0
	for foot: String in was:
		if not will.has(foot):
			continue
		var f := Foot.new()
		f.at = foot_at(foot)
		f.stands = _feet[foot].stands if _feet.has(foot) else _stands(_clips[playing], foot, _phase)
		if f.stands:
			# Those that have to step without a gait to do it go two by two, after the ones already in the air.
			f.waits = _blend * (0.4 + 0.5 * (turn % 2))
			turn += 1
		feet[foot] = f
	_feet = feet


## Where the clip alone has the feet that matter now.
func _feet_now() -> Dictionary[String, Vector3]:
	var out: Dictionary[String, Vector3] = {}
	for foot in _feet:
		out[foot] = foot_at(foot)
	return out


## Puts every foot that is still on its way where it is to be, whatever the pose between two clips does with it.
func _step_over(clean: Dictionary[String, Vector3], dt: float) -> void:
	if clean.is_empty():
		return
	var clip: Dictionary = _clips[playing]
	var pace: float = _rate / float(clip["seconds"])
	var moment := _phase + dt * pace
	for foot: String in clean:
		var f := _feet[foot]
		var c: Dictionary = clip["contacts"][foot]
		var to: Vector3 = clean[foot]
		var down := _stands(clip, foot, moment)
		if f.stands:
			# The ground goes by under the animal.
			f.at += (Vector3(-_state["slip"], 0, _state["speed"]) - Vector3(0, _state["turn"], 0).cross(f.at)) * dt
			f.waits -= dt
			var steps := clip.has("cycle") and c.has("up") and pace > 0.05
			var late := f.at.distance_to(to) > REACH * size
			if steps and not down or late or not steps and f.waits <= 0.0:
				f.stands = false
				_send_foot(f, to, down, fposmod(c["down"] - moment, 1.0) / pace if steps else INF)
		elif f.takes == 0.0:
			_send_foot(f, to, down or pace <= 0.05, fposmod(c["down"] - moment, 1.0) / pace if pace > 0.05 and c.has("up") else INF)
		if not f.stands:
			f.gone += dt
			var part := minf(f.gone / maxf(f.takes, 0.001), 1.0)
			if part >= 1.0 and _eased >= _blend:
				_feet.erase(foot)
				continue
			f.at = to + f.off * (1.0 - part * part * part * (part * (part * 6.0 - 15.0) + 10.0)) + Vector3.UP * f.lifts * sin(PI * part)
		_put(foot, f.at)


## A foot leaves for where the clip has it: in the clip's own step if it is taking one that lasts long enough, or else in one of its own.
func _send_foot(f: Foot, to: Vector3, down: bool, lands_in: float) -> void:
	f.off = f.at - to
	f.gone = 0.0
	var far := Vector2(f.off.x, f.off.z).length()
	var least := _blend * clampf(far / (0.16 * size), 0.1, 1.0)
	f.takes = least if down else clampf(lands_in, least, maxf(_blend, least))
	f.lifts = maxf(0.0, STEP_UP * far - maxf(f.off.y, 0.0)) if down or lands_in < least else 0.0


## Bends a leg until its foot is at a place in this node's space. The foot keeps the way it points.
func _put(foot: String, at: Vector3) -> void:
	if not _legs.has(foot):
		_legs[foot] = _leg_of(foot)
	var leg := _legs[foot]
	var c: Dictionary = _clips[playing]["contacts"][foot]
	var joint := skeleton.find_bone(c["joint"])
	var own := skeleton.get_bone_global_pose(joint)
	var want := at - own.basis * Vector3(c["point"][0], c["point"][1], c["point"][2])
	# From the hip down: how each bone lies, and how far it is off the straight line to the foot.
	var hip := skeleton.get_bone_global_pose(leg[-1]).origin
	var line := (own.origin - hip).normalized()
	var ways: Array[Vector3] = []
	var axes: Array[Vector3] = []
	var bends: Array[float] = []
	var below := own.origin
	for b in leg:
		var top := skeleton.get_bone_global_pose(b).origin
		var way := below - top
		var axis := line.cross(way)
		ways.append(way)
		axes.append(axis.normalized() if axis.length_squared() > 1e-10 else Vector3.RIGHT)
		bends.append(line.angle_to(way))
		below = top
	# All of them bend more, or less, by one share, until the foot is as far from the hip as it has to be. The leg keeps
	# its own kind of bend that way, and no knee can flip over.
	var far := hip.distance_to(want)
	var low := 0.0
	var high := 1.0
	while high < 3.0 and _reach(ways, axes, bends, high).length() > far:
		low = high
		high += 0.5
	for i_try in 12:
		var half := (low + high) * 0.5
		if _reach(ways, axes, bends, half).length() > far:
			low = half
		else:
			high = half
	var share := (low + high) * 0.5
	var round := Quaternion(_reach(ways, axes, bends, share).normalized(), (want - hip).normalized())
	var turns: Array[Quaternion] = []
	for i in leg.size():
		turns.append(round * Quaternion(axes[i], bends[i] * (share - 1.0)))
	for i in range(leg.size() - 1, -1, -1):
		var b := leg[i]
		var above := skeleton.get_bone_global_pose(skeleton.get_bone_parent(b)).basis.get_rotation_quaternion()
		# What the bones above have turned by is in `above` already.
		var extra := turns[i] * (turns[i + 1].inverse() if i + 1 < leg.size() else Quaternion.IDENTITY)
		skeleton.set_bone_pose_rotation(b, (above.inverse() * extra * above * skeleton.get_bone_pose_rotation(b)).normalized())
	var last := skeleton.get_bone_global_pose(skeleton.get_bone_parent(joint)).basis.get_rotation_quaternion()
	skeleton.set_bone_pose_rotation(joint, (last.inverse() * own.basis.get_rotation_quaternion()).normalized())


## From hip to foot, with every bone at this share of its bend.
static func _reach(ways: Array[Vector3], axes: Array[Vector3], bends: Array[float], share: float) -> Vector3:
	var sum := Vector3.ZERO
	for i in ways.size():
		sum += ways[i].rotated(axes[i], bends[i] * (share - 1.0))
	return sum


## Up from the foot, as far as the bones are its own and no other foot's.
func _leg_of(foot: String) -> PackedInt32Array:
	var feet: Dictionary = _clips[playing]["contacts"]
	var others := {}
	for other: String in feet:
		if other != foot:
			var b := skeleton.find_bone(feet[other]["joint"])
			while b >= 0:
				others[b] = true
				b = skeleton.get_bone_parent(b)
	var out := PackedInt32Array()
	var mine := skeleton.get_bone_parent(skeleton.find_bone(feet[foot]["joint"]))
	while mine >= 0 and not others.has(mine):
		out.append(mine)
		mine = skeleton.get_bone_parent(mine)
	return out


func _set_pace(dt := 0.0) -> void:
	var clip: Dictionary = _clips[playing]
	var turn := _turn
	_rate = _own if playing == "idle" else 1.0
	if clip["speed"] > 0.0:
		_rate = absf(_state["speed"]) / clip["speed"]
	elif clip["side"] != 0.0:
		_rate = absf(_state["slip"] / clip["side"])
	elif clip["turn"] != 0.0:
		_rate = absf(turn / clip["turn"])
	_tree["parameters/%s_pace/scale" % playing] = _rate
	var most: float = _groups[playing]["turn"]
	if most != 0.0:
		# The leaning clips set the feet down elsewhere, so going over to them at once would throw a leg across.
		var want := clampf(turn / maxf(most * _rate, 0.001), -1.0, 1.0)
		_lean = want if is_nan(_lean) else move_toward(_lean, want, dt / maxf(_blend, 0.2))
		_tree["parameters/%s/blend_position" % playing] = _lean


## Follows the clip's own clock, to say when its events and footfalls happen.
func _tell(dt: float) -> void:
	var clip: Dictionary = _clips[playing]
	var before := _phase
	var after := before + dt * _rate / float(clip["seconds"])
	for e: Array in clip.get("events", []):
		if e.size() == 2 and _passed(e[1] / clip["seconds"], before, after, clip["loop"]):
			cue.emit(e[0])
	if clip.has("cycle"):
		var feet: Dictionary = clip.get("contacts", {})
		for foot: String in feet:
			if _passed(feet[foot]["down"], before, after, true):
				stepped.emit(foot, foot_at(foot))
	_phase = fposmod(after, 1.0) if clip["loop"] else minf(after, 1.0)


func _passed(mark: float, before: float, after: float, loops: bool) -> bool:
	return mark >= before and mark < after or loops and mark + 1.0 >= before and mark + 1.0 < after


## Where the part of a foot that stands on the ground is now, in this node's space.
func foot_at(foot: String) -> Vector3:
	var c: Dictionary = _clips[playing]["contacts"][foot]
	var p: Array = c["point"]
	return skeleton.get_bone_global_pose(skeleton.find_bone(c["joint"])) * Vector3(p[0], p[1], p[2])
