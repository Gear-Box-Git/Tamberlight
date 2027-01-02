class_name AudioDirector
extends Node
## All sound in the game. Add one to the main scene. It finds the `Game` autoload by itself, makes
## its own sound buses, and does nothing harmful if either is missing. See client/audio/README.md.

## An important sound just played. Show `text` if the player wants sounds described.
signal captioned(text: String)
## A sound started, once or as a loop. `at` is where, or null if it has no place. For checks.
signal played(id: String, at: Variant)

const CAPTIONS := {
	"alarm.stall": "Stall warning", "alarm.heat": "Heat warning", "alarm.gear": "Landing gear warning",
	"alarm.fuel": "Low fuel warning", "alarm.caution": "Caution tone",
	"alarm.missile": "Missile warning",
}
## Bus, and the bus it feeds. Effects, Speech, Music and Voice are the player's volume settings.
## Around is everything that makes way for speech and alarms.
const BUSES := [["Effects", "Master"], ["Speech", "Master"], ["Music", "Master"], ["Voice", "Master"], ["Radio", "Voice"],
	["Around", "Effects"], ["UI", "Effects"],
	["Ship", "Around"], ["Outside", "Around"], ["World", "Around"], ["Foot", "Around"]]
## Decibels that the rest gives way under speech and alarms.
const MAKE_WAY := -5.0
const TOWERS := {5: "corrin", 6: "corrin", 7: "vantry", 51: "picket"} # nothing is recorded for the last yet
## Sounds at once: with a place, and as many without. More than ALIKE of one kind are only louder, not more.
const ONE_SHOTS := 24
const ALIKE := 6
## A placed sound is heard as far as this many times its radius.
const REACH := 40.0
## Who keeps their player when all are taken, in decibels over how loud it is: what the player does
## before what others do, and an alarm before everything.
const OWN := 200.0
const ALARM := 400.0
## Ships heard at once, nearest first, and how far off they still are.
const SHIPS := 6
const SHIP_EARSHOT := 8000.0
## A raider nearer than this, in metres, is a fight.
const FIGHT := 15000.0
## This near the middle of the ship the player is in, a sound belongs to her. Half the longest one and a little.
const DECK := 160.0
## Every player with a place belongs to this group, so that Guard can look after it.
const PLACED := &"placed_sounds"

static var current: AudioDirector

var ships: Dictionary[int, ShipSound] = {}
## The ships that can be heard, nearest first. All others are left alone and cost nothing.
var heard_ships: Array[int] = []
var cues := MusicCues.new()
## Doors, feet, places and so on: each listens to the same events.
var parts: Array[SoundPart] = []
## What is drawn, by id: `nodes`, `ships`, `people`, `crates`, `places`. Null outside the full game.
var stage: Node
## True while the player stands in a room that has air, whatever the sky outside is. PlaceSound sets it.
var room_air := false
## Air around the player's ears: the cabin's, not the sky's, when aboard.
var air_here := AudioMix.SEA_AIR
## How much air is left in the room of the ship around the player's ears, 0 to 1. StorySound sets it.
var lock_air := 1.0
var aboard := -1
var helmet := false
var _game: Node
var _look := 0.0
## The ship the player is in and where it was drawn in the last frame.
var _deck_of := -1
var _deck := Transform3D()
## Where the middle of the drawn world was at last, as Game.true_place gives it.
var _origin: Array = []
## By ship, the seconds it is still attended to, so that one that goes out of earshot fades.
var _near: Dictionary[int, float] = {}
var _flat: Array[AudioStreamPlayer] = []
var _placed: Array[AudioStreamPlayer3D] = []
## What each of those players says, and how much that is worth.
var _saying: Dictionary[Node, String] = {}
var _worth: Dictionary[Node, float] = {}
var _beds: Dictionary[String, LoopLayer] = {}
var _bed := ""
var _speech: Array[String] = []
var _speaker: AudioStreamPlayer
var _music: AudioStreamPlayer
var _breath: LoopLayer
var _effort := 0.0
var _alarm := 0.0
## Seconds that have passed, and by caption when its sound was last heard and last said.
var _clock := 0.0
var _heard_at: Dictionary[String, float] = {}
var _told_at: Dictionary[String, float] = {}
## Since when nothing at all has come out, though something should, in ms. -1 while all is well.
var _dead := -1


func _enter_tree() -> void:
	current = self
	_make_buses()


func _exit_tree() -> void:
	if current == self:
		current = null
		SoundBank._shared = null


func _ready() -> void:
	_speaker = _new_player("Speech")
	_speaker.finished.connect(_next_speech)
	_music = _new_player("Music")
	stage = get_parent().get("entities") if get_parent() else null
	for part: SoundPart in [PersonSound.new(), PlaceSound.new(), DoorSound.new(), CargoSound.new(), ShipKnocks.new(), WeatherSound.new(), WickSound.new(), FightSound.new(), CabinSound.new(), StorySound.new(), AnimalSound.new()]:
		part.director = self
		add_child(part)
		parts.append(part)
	add_child(Deck.new())
	add_child(Guard.new())
	listen_to(get_node_or_null("/root/Game"))
	# The interface comes first, and found no buses to set the player's volumes on.
	var ui: Variant = get_parent().get("ui") if get_parent() else null
	if ui is Node and ui.has_method("_apply"):
		for key: String in ui.BUSES:
			ui._apply(key)


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST:
		hush()


## Connects to the Game autoload, or to a stand-in with the same signals and methods.
func listen_to(game: Node) -> void:
	_game = game
	if game == null:
		return
	game.connect("spawned", _on_spawned)
	game.connect("despawned", _on_despawned)
	game.connect("state_changed", _on_state)
	game.connect("event", on_event)
	game.connect("disconnected", func(_why: Variant) -> void: _leave())
	# Back after a lost connection, the server tells everything anew. None of that has just happened.
	if game.has_signal("connected"):
		game.connect("connected", func(_you: Variant) -> void: _forget())
	if game.has_signal("origin_moved"):
		game.connect("origin_moved", _on_origin)


## The game moved everything it draws. A sound that still plays moves with it, or stays behind in another frame.
func _on_origin() -> void:
	_look = 0.0
	var was := _origin
	_origin = _game.call("true_place", Vector3.ZERO)
	for p in _placed:
		if not p.playing or (aboard >= 0 and p.position.distance_to(_deck.origin) < DECK):
			continue # aboard, _carry_along does it
		if was.is_empty() or was[0] != _origin[0]:
			p.stop()
		else:
			p.position += Vector3(was[1] - _origin[1], was[2] - _origin[2], was[3] - _origin[3])


## The player left the world. Loops and music fade out by themselves, as nothing asks for them any more.
func _leave() -> void:
	for id: int in ships.keys():
		_on_despawned(id)
	for p: Node in _flat + _placed:
		p.stop()
	_speech.clear()
	_speaker.stop()
	_alarm = 0.0
	_effort = 0.0
	room_air = false
	cues = MusicCues.new()
	_heard_at.clear()
	_told_at.clear()
	_forget()
	set_place("")


func _forget() -> void:
	for part in parts:
		part.forget()


## Stops every sound in the game for good, and the game with it. For when it closes: Godot counts a sound
## that still plays then as a fault. Give it a tenth of a second after this.
func hush() -> void:
	get_tree().paused = true
	_speech.clear()
	for kind: String in ["AudioStreamPlayer", "AudioStreamPlayer3D"]:
		for p: Node in get_tree().root.find_children("*", kind, true, false):
			p.stop()


## Plays a sound with no position: your ship, your hands, the interface.
func play(id: String, extra_db := 0.0) -> void:
	if not SoundBank.shared().has(id):
		return
	var item := SoundBank.shared().items[id]
	var alarm := id.begins_with("alarm/")
	var worth: float = item["gain"] + extra_db + (ALARM if alarm else OWN)
	var p := _take(_flat, id, worth)
	if p == null:
		return
	_start(p, id, extra_db, 1.0, worth)
	if alarm:
		_alarm = p.stream.get_length()


## Plays a sound at a place in the drawn world. `pitch_spread` 0.05 is up to 5% either way.
## `own` is for what the player does, such as their own steps: nobody else's sound takes its player.
func play_at(id: String, at: Vector3, extra_db := 0.0, pitch_spread := 0.04, own := false) -> void:
	if not SoundBank.shared().has(id):
		return
	var item := SoundBank.shared().items[id]
	var unit := maxf(item["radius"], 1.0)
	var ear := get_viewport().get_camera_3d()
	var away := ear.global_position.distance_to(at) / unit if ear else 1.0
	if not at.is_finite() or away > REACH:
		return
	var worth: float = item["gain"] + extra_db - linear_to_db(maxf(away, 1.0)) + (OWN if own else 0.0)
	var p: AudioStreamPlayer3D = _take(_placed, id, worth)
	if p == null:
		return
	p.global_position = at
	p.unit_size = unit
	p.max_distance = unit * REACH
	_start(p, id, extra_db, randf_range(1.0 - pitch_spread, 1.0 + pitch_spread), worth)


## A sound just played or still goes on, `db` loud before distance. Puts it into words if it matters and can
## be heard, see SoundCaptions. `at` is null for a sound with no place. `asked` is for a part that says it matters.
func describe(id: String, at: Variant, db: float, asked := false) -> void:
	var entry := SoundCaptions.entry(id)
	if entry.is_empty() or (entry[1] & SoundCaptions.ASKED and not asked) or (at == null and not entry[1] & SoundCaptions.FLAT):
		return
	var item := SoundBank.shared().items[id]
	var ear := get_viewport().get_camera_3d()
	if at != null and ear:
		# As Godot makes a placed sound fainter, up to where it is gone.
		var unit := maxf(item["radius"], 1.0)
		var away: float = ear.global_position.distance_to(at) / unit
		db += linear_to_db(clampf(1.0 - away / REACH, 0.0001, 1.0) / maxf(away, 1.0))
	# With thin air, and in a helmet, the world is turned down. The player's own volume settings do not count.
	if item["bus"] == "World":
		db += AudioMix.to_db(AudioMix.air_gain(air_here)) - (4.0 if helmet else 0.0)
	if db < SoundCaptions.FAINT:
		return
	var words: String = entry[0]
	var quiet_for: float = _clock - _heard_at.get(words, -INF)
	_heard_at[words] = _clock
	if (entry[1] & SoundCaptions.ONCE and quiet_for < 6.0) or _clock - _told_at.get(words, -INF) < 0.5:
		return
	_told_at[words] = _clock
	var where := SoundCaptions.direction(ear.global_transform, at) if at != null and ear else ""
	captioned.emit(words if where == "" else words + ", " + where)


## Somebody, or some beast, treads at `at`. Only what is behind the player is news.
func steps_behind(at: Vector3, db: float) -> void:
	var ear := get_viewport().get_camera_3d()
	if ear and ear.global_basis.z.dot(at - ear.global_position) > 0.0:
		describe("step/concrete_walk", at, db, true)


## Call when a foot touches down. Surface: deck, grate, concrete, tile, dust, stone or wood.
func footstep(surface: String, gait: String, at: Vector3) -> void:
	var id := "step/%s_%s" % [surface, gait]
	play_at(id if SoundBank.shared().has(id) else "step/concrete_walk", at)
	if randf() < 0.4:
		play_at("foot/cloth", at + Vector3.UP)


## Background sound of a place, such as "vantry_street". Fades over about two seconds.
func set_place(bed: String) -> void:
	if bed != "" and not SoundBank.shared().has("bed/" + bed):
		push_warning("no place sound called " + bed)
		return
	_bed = bed


## How hard the player is working, 0 to 1. Heard as breathing, only inside a helmet.
func set_effort(effort: float) -> void:
	_effort = clampf(effort, 0.0, 1.0)


## Tells MusicCues where the ship is and who flies what.
func _hear_cues(dt: float, me: Dictionary) -> void:
	cues.here = str(me.get("here", ""))
	cues.quiet = _quiet(me)
	var s := ships.get(aboard) as ShipSound
	var landing := _dict(me, "landing")
	var down: bool = landing.get("state", "") in ["down", "landed", "leaving"] or landing.get("leaving", false)
	# Only who flies the ship is told how she is doing.
	var maker := s.maker if s and s._fitted and not _dict(me, "own_ship").is_empty() else ""
	play_music(cues.moved(dt, _dict(s._state, "pose") if s else {}, maker, down))


## No music starts with a raider near who can still fight, with a missile on its way, or while a Wick drive has any light out.
func _quiet(me: Dictionary) -> bool:
	if ships.has(aboard) and float(_dict(ships[aboard]._state, "ship").get("dimmed", 0.0)) > 0.0:
		return true
	var fight := _dict(me, "combat")
	return not fight.get("incoming", []).is_empty() or fight.get("contacts", []).any(func(c: Dictionary) -> bool:
		return c.get("raider", false) and c.get("status") == "Working" and c.get("far", 0.0) < FIGHT)


func play_music(id: String) -> void:
	if id == "" or _music.playing:
		return
	_music.stream = SoundBank.shared().stream(id)
	_music.volume_db = SoundBank.shared().items[id]["gain"]
	_music.play()


## Queues speech between radio clicks. Lines wait their turn rather than talk over each other.
func radio(line: String) -> void:
	if not SoundBank.shared().has("voice/" + line):
		return
	_speech.append_array(["radio/open", "voice/" + line, "radio/close"])
	if not _speaker.playing:
		_next_speech()


## The recorded line for a TowerLine, named as in data/dialogue/tower.ron.
static func tower_line(station: int, line: Variant) -> String:
	var kind := str(line.get("type", "")) if line is Dictionary else str(line)
	var start := "tower_%s_" % TOWERS.get(station, "corrin")
	match kind:
		"Cleared": return start + "cleared_%d" % (int(line["pad"]) + 1)  # pads count from 0, their signs and the words from 1
		"Queue": return start + "queue_%d" % int(line["place"])
		"TooFast": return start + "too_fast"
		"Landed": return start + "landed"
	return ""


## A tl_core GameEvent as a dictionary.
func on_event(e: Dictionary) -> void:
	for part in parts:
		part.on_event(e)
	match str(e.get("type", "")):
		"Tower":
			radio(tower_line(int(e["station"]), e["line"]))
			if e["line"] is Dictionary and e["line"].get("type") == "Cleared":
				play_music(cues.cleared(int(e["station"])))
		"JobChanged":
			play("ui/job")
			if e.get("done", false):
				play_music(cues.paid())
		"Paid":
			play("ui/paid" if int(e["amount"]) >= 0 else "ui/message")
		"Speech":
			radio(str(e.get("line", "")))
		"Said", "Asked", "SwapAsked":
			play("ui/message", -6.0)
		"SwapOver":
			play("ui/ok" if e["done"] else "ui/back")
		"Make" when e["value"] is Dictionary and e["value"].get("type") in ["Ready", "Happened"]:
			play("ui/message", -6.0)


func _process(dt: float) -> void:
	_clock += dt
	SoundBank.shared().load_ahead()
	var me: Dictionary = _game.call("local_state") if _game else {}
	aboard = int(_game.call("ship_of", me["id"])) if me.has("id") else -1
	var person: Dictionary = me.get("person", {}) if me.get("person") is Dictionary else {}
	helmet = person.get("helmet_on", false)
	var world: Variant = get_parent().get("world")
	var sky: float = (world as World).surroundings.get("air_density", 0.0) if world is World else me.get("air_density", 0.0)
	# Rooms on a station have their own air. A place with a background sound is one you can hear in.
	var cabin: float = minf(lock_air, ships[aboard].room_air) if ships.has(aboard) else 1.0
	air_here = AudioMix.SEA_AIR * cabin if aboard >= 0 or room_air or _bed != "" else sky
	_hear_ships(dt, me)
	_hear_cues(dt, me)
	for part in parts:
		part.hear(dt, me)
	_hear_place(dt)
	if not me.has("id") and _music.playing:
		_fade(_music, dt)
	if aboard < 0:
		for p in _flat:
			if p.bus == &"Ship" and p.playing:
				_fade(p, dt)
	_alarm = maxf(_alarm - dt, 0.0)
	_shape_buses(dt)
	_stay_alive()


## Something that is no number may still get into the mix. It then stays in the effects for ever, and nothing in
## the game is heard again. The background is never quite silent, so total silence means that, and new effects end it.
func _stay_alive() -> void:
	var due: bool = _bed != "" and _beds.has(_bed) and _beds[_bed].player.playing and _beds[_bed].level > 0.1
	var peak := AudioServer.get_bus_peak_volume_left_db(AudioServer.get_bus_index("Around"), 0)
	if peak > -190.0 or not (due or ships.has(aboard) and ships[aboard].is_humming()):
		_dead = -1
	elif _dead < 0:
		_dead = Time.get_ticks_msec()
	if _dead < 0 or Time.get_ticks_msec() - _dead < 2000:
		return
	_dead = -1
	push_warning("the sound had died and was started again")
	for i in AudioServer.bus_count:
		for n in AudioServer.get_bus_effect_count(i):
			var effect := AudioServer.get_bus_effect(i, n)
			AudioServer.remove_bus_effect(i, n)
			AudioServer.add_bus_effect(i, effect, n)


## For what was left behind while it still sounded.
func _fade(p: AudioStreamPlayer, dt: float) -> void:
	p.volume_db -= 40.0 * dt
	if p.volume_db < -50.0:
		p.stop()


## Moves what sounds aboard on with the ship, or a door or a step is left behind as she flies. Runs once the
## game has moved everything and before anybody plays a sound at its new place.
class Deck:
	extends Node
	func _init() -> void: process_priority = -50
	func _process(_dt: float) -> void: (get_parent() as AudioDirector)._carry_along()


## Runs after everything has moved, and again just before the players look where they are, which they do in the
## physics step. One player, or the camera, at a place that is no number would silence the
## whole game for good, so the player stops and the ears stay where they last were.
class Guard:
	extends Node
	var ears := AudioListener3D.new()
	func _init() -> void:
		process_priority = 1000
		process_physics_priority = -1000
		add_child(ears)
	func _process(_dt: float) -> void: _look()
	func _physics_process(_dt: float) -> void: _look()
	func _look() -> void:
		for p: AudioStreamPlayer3D in get_tree().get_nodes_in_group(PLACED):
			if p.playing and not p.global_transform.is_finite():
				p.stop()
		var camera := get_viewport().get_camera_3d()
		if camera == null or camera.global_transform.is_finite():
			if camera:
				ears.global_transform = camera.global_transform
			if ears.is_current():
				ears.clear_current()
		elif not ears.is_current():
			ears.make_current()


func _carry_along() -> void:
	var deck: Transform3D = _game.call("transform_of", aboard) if _game and aboard >= 0 else Transform3D()
	if aboard >= 0 and aboard == _deck_of and deck != _deck:
		var on := deck * _deck.affine_inverse()
		for p in _placed:
			if p.playing and p.global_position.distance_to(_deck.origin) < DECK:
				p.global_position = on * p.global_position
	_deck_of = aboard
	_deck = deck


func _hear_ships(dt: float, me: Dictionary) -> void:
	_look -= dt
	if _look <= 0.0 or (aboard >= 0 and not aboard in heard_ships):
		_look = 0.25
		_choose_ships()
	for id: int in _near.keys():
		if not ships.has(id):
			_near.erase(id)
			continue
		var s := ships[id]
		var chosen := id in heard_ships
		_near[id] = 0.6 if chosen else _near[id] - dt
		s.global_transform = _game.call("transform_of", id) if _game else Transform3D()
		if id == aboard:
			s.set_own(_dict(me, "own_ship"), _dict(me, "pilot"))
		s.hear(dt, id == aboard, air_here if chosen else 0.0)
		if _near[id] <= 0.0:
			_near.erase(id)


## Your own ship, and the nearest that have air between you and them.
func _choose_ships() -> void:
	var camera := get_viewport().get_camera_3d()
	var found: Array[Array] = []
	for id: int in ships:
		var s := ships[id]
		if _game:
			s.global_transform = _game.call("transform_of", id)
		if id == aboard:
			found.append([-1.0, id])
		elif AudioMix.outside_gain(air_here, float(s._state.get("air_density", 0.0))) > 0.0:
			var away := camera.global_position.distance_to(s.global_position) if camera else 0.0
			if away < SHIP_EARSHOT:
				# Two ships equally far off must not take turns.
				found.append([away * (0.8 if _near.has(id) else 1.0), id])
	found.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
	heard_ships.clear()
	for f in found.slice(0, SHIPS):
		heard_ships.append(f[1])
		_near[f[1]] = 0.6


func _hear_place(dt: float) -> void:
	if _bed != "" and not _beds.has(_bed):
		_beds[_bed] = LoopLayer.new(self, "bed/" + _bed, false, 2.0, 2.0)
	for name: String in _beds:
		_beds[name].to((0.2 if aboard >= 0 else 1.0) if name == _bed else 0.0, dt)
	if helmet and aboard < 0 and _breath == null:
		_breath = LoopLayer.new(self, "foot/breath_calm", false, 1.0, 0.5)
	if _breath:
		_breath.to((0.35 + 0.65 * _effort) if helmet and aboard < 0 else 0.0, dt, 1.0 + 0.35 * _effort)


func _shape_buses(dt: float) -> void:
	var carry := AudioMix.air_gain(air_here)
	var k := 1.0 - exp(-dt * 5.0)
	# Aboard, "Outside" is air on your own hull. Its layers already follow density, so only dull it.
	var hull: float = ships[aboard].density if ships.has(aboard) else air_here
	_cut("Outside", minf(AudioMix.air_cutoff(hull), 5000.0 if aboard >= 0 else 18000.0), k)
	_cut("World", 2500.0 if helmet else AudioMix.air_cutoff(air_here), k)
	_level("World", AudioMix.to_db(carry) - (4.0 if helmet else 0.0), k)
	# With no air, your own steps still reach you through the boots.
	_cut("Foot", lerpf(350.0, 18000.0, carry), k)
	_level("Foot", lerpf(-8.0, 0.0, carry), k)
	# Out of the way at once, and back slowly, or a repeated alarm would make the rest pump.
	var way := MAKE_WAY if _speaker.playing or _alarm > 0.0 else 0.0
	var duck: AudioEffectAmplify = AudioServer.get_bus_effect(AudioServer.get_bus_index("Around"), 0)
	duck.volume_db = lerpf(duck.volume_db, way, 1.0 - exp(-dt * (12.0 if way < duck.volume_db else 1.5)))


func _make_buses() -> void:
	for pair: Array in BUSES:
		if AudioServer.get_bus_index(pair[0]) < 0:
			AudioServer.add_bus()
			AudioServer.set_bus_name(AudioServer.bus_count - 1, pair[0])
		var i := AudioServer.get_bus_index(pair[0])
		AudioServer.set_bus_send(i, pair[1])
		if AudioServer.get_bus_effect_count(i) == 0:
			if pair[0] in ["Outside", "World", "Foot"]:
				var f := AudioEffectLowPassFilter.new()
				f.cutoff_hz = 18000.0
				AudioServer.add_bus_effect(i, f)
			elif pair[0] == "Around":
				AudioServer.add_bus_effect(i, AudioEffectAmplify.new())
	if AudioServer.get_bus_effect_count(0) == 0:
		var limit := AudioEffectHardLimiter.new()
		limit.ceiling_db = -1.0
		AudioServer.add_bus_effect(0, limit)


func _cut(bus: String, hz: float, k: float) -> void:
	var f: AudioEffectFilter = AudioServer.get_bus_effect(AudioServer.get_bus_index(bus), 0)
	f.cutoff_hz = lerpf(f.cutoff_hz, hz, k)


func _level(bus: String, db: float, k: float) -> void:
	var i := AudioServer.get_bus_index(bus)
	AudioServer.set_bus_volume_db(i, lerpf(AudioServer.get_bus_volume_db(i), db, k))


func _on_spawned(id: int, info: Dictionary) -> void:
	_on_despawned(id)
	if info.get("kind", {}).get("type") == "Ship":
		var s := ShipSound.new()
		s.director = self
		add_child(s)
		ships[id] = s
		_look = 0.0


func _on_despawned(id: int) -> void:
	if ships.has(id):
		ships[id].queue_free()
		ships.erase(id)
		heard_ships.erase(id)


func _on_state(id: int, state: Dictionary) -> void:
	if ships.has(id):
		ships[id].set_state(state)


func _next_speech() -> void:
	if not _speech.is_empty():
		var id: String = _speech.pop_front()
		_speaker.stream = SoundBank.shared().stream(id)
		_speaker.volume_db = SoundBank.shared().items[id]["gain"]
		_speaker.play()


func _start(p: Node, id: String, extra_db: float, pitch: float, worth: float) -> void:
	var item := SoundBank.shared().items[id]
	p.stream = SoundBank.shared().stream(id)
	p.bus = item["bus"]
	p.volume_db = float(item["gain"]) + extra_db
	p.pitch_scale = pitch
	p.play()
	_saying[p] = id
	_worth[p] = worth
	played.emit(id, p.global_position if p is AudioStreamPlayer3D else null)
	if item.has("caption"):
		captioned.emit(CAPTIONS.get(item["caption"], ""))
	elif not p is AudioStreamPlayer3D:
		describe(id, null, float(item["gain"]) + extra_db)
	elif worth < OWN * 0.5: # the player knows what they did themselves
		describe(id, (p as AudioStreamPlayer3D).global_position, float(item["gain"]) + extra_db)


## A player for a sound worth this much: a free one, or once enough of them play, or enough of this kind, the one
## that is worth least. Null if they are all worth more.
func _take(pool: Array, id: String, worth: float) -> Node:
	var spare: Node = null
	var least: Node = null
	var like: Node = null
	var least_worth := INF
	var like_worth := INF
	var alike := 0
	for p: Node in pool:
		if not p.playing:
			spare = p
			continue
		# What is nearly over is missed less.
		var now: float = _worth[p] - 20.0 * p.get_playback_position() / p.stream.get_length()
		if now < least_worth:
			least_worth = now
			least = p
		if _saying[p] == id:
			alike += 1
			if now < like_worth:
				like_worth = now
				like = p
	if alike >= ALIKE:
		return like if like_worth < worth else null
	if spare == null and pool.size() < ONE_SHOTS:
		if is_same(pool, _flat):
			spare = _new_player("Effects")
		else:
			spare = AudioStreamPlayer3D.new()
			(spare as AudioStreamPlayer3D).attenuation_filter_cutoff_hz = 9000.0
			spare.add_to_group(PLACED)
			add_child(spare)
		pool.append(spare)
	return spare if spare else least if least_worth < worth else null


func _new_player(bus: String) -> AudioStreamPlayer:
	var p := AudioStreamPlayer.new()
	p.bus = bus
	add_child(p)
	return p


static func _dict(from: Dictionary, key: String) -> Dictionary:
	return from[key] if from.get(key) is Dictionary else {}
