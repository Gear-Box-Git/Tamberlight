class_name AudioDirector
extends Node
## All sound in the game. Add one to the main scene. It finds the `Game` autoload by itself, makes
## its own sound buses, and does nothing harmful if either is missing. See client/audio/README.md.

## An important sound just played. Show `text` if the player wants sounds described.
signal captioned(text: String)

const CAPTIONS := {
	"alarm.stall": "Stall warning", "alarm.heat": "Heat warning", "alarm.gear": "Landing gear warning",
	"alarm.fuel": "Low fuel warning", "alarm.caution": "Caution tone",
	"alarm.missile": "Missile warning",
}
## Bus, and the bus it feeds. Effects, Speech, Music and Voice are the player's volume settings.
const BUSES := [["Effects", "Master"], ["Speech", "Master"], ["Music", "Master"], ["Voice", "Master"],
	["Ship", "Effects"], ["Outside", "Effects"], ["World", "Effects"], ["Foot", "Effects"], ["UI", "Effects"]]
const TOWERS := {5: "corrin", 6: "corrin", 7: "vantry", 51: "picket"} # nothing is recorded for the last yet
const ONE_SHOTS := 24

static var current: AudioDirector

var ships: Dictionary[int, ShipSound] = {}
var cues := MusicCues.new()
## Doors, feet, places and so on: each listens to the same events.
var parts: Array[SoundPart] = []
## What is drawn, by id: `nodes`, `ships`, `people`, `crates`, `places`. Null outside the full game.
var stage: Node
## True while the player stands in a room that has air, whatever the sky outside is. PlaceSound sets it.
var room_air := false
## Air around the player's ears: the cabin's, not the sky's, when aboard.
var air_here := AudioMix.SEA_AIR
var aboard := -1
var helmet := false
var _game: Node
var _flat: Array[AudioStreamPlayer] = []
var _placed: Array[AudioStreamPlayer3D] = []
var _beds: Dictionary[String, LoopLayer] = {}
var _bed := ""
var _speech: Array[String] = []
var _speaker: AudioStreamPlayer
var _music: AudioStreamPlayer
var _breath: LoopLayer
var _effort := 0.0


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
	for part: SoundPart in [PersonSound.new(), PlaceSound.new(), DoorSound.new(), CargoSound.new(), ShipKnocks.new(), WeatherSound.new(), WickSound.new()]:
		part.director = self
		add_child(part)
		parts.append(part)
	listen_to(get_node_or_null("/root/Game"))


## Connects to the Game autoload, or to a stand-in with the same signals and methods.
func listen_to(game: Node) -> void:
	_game = game
	if game == null:
		return
	game.connect("spawned", _on_spawned)
	game.connect("despawned", _on_despawned)
	game.connect("state_changed", _on_state)
	game.connect("event", on_event)
	game.connect("disconnected", func(_why: Variant) -> void:
		for id: int in ships.keys():
			_on_despawned(id)
		room_air = false
		for part in parts:
			part.forget()
		set_place(""))


## Plays a sound with no position: your ship, your hands, the interface.
func play(id: String, extra_db := 0.0) -> void:
	var p := _free(_flat)
	if p == null:
		p = _new_player("Effects")
		_flat.append(p)
	_start(p, id, extra_db, 1.0)


## Plays a sound at a place in the drawn world. `pitch_spread` 0.05 is up to 5% either way.
func play_at(id: String, at: Vector3, extra_db := 0.0, pitch_spread := 0.04) -> void:
	var p := _free(_placed)
	if p == null:
		p = AudioStreamPlayer3D.new()
		p.attenuation_filter_cutoff_hz = 9000.0
		add_child(p)
		_placed.append(p)
	p.global_position = at
	p.unit_size = maxf(SoundBank.shared().items.get(id, {}).get("radius", 2.0), 1.0)
	p.max_distance = p.unit_size * 40.0
	_start(p, id, extra_db, randf_range(1.0 - pitch_spread, 1.0 + pitch_spread))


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


func play_music(id: String) -> void:
	if id == "" or _music.playing:
		return
	_music.stream = SoundBank.shared().stream(id)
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
		"Cleared": return start + "cleared_%d" % int(line["pad"])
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
	var me: Dictionary = _game.call("local_state") if _game else {}
	aboard = int(_game.call("ship_of", me["id"])) if me.has("id") else -1
	var person: Dictionary = me.get("person", {}) if me.get("person") is Dictionary else {}
	helmet = person.get("helmet_on", false)
	var world: Variant = get_parent().get("world")
	var sky: float = (world as World).surroundings.get("air_density", 0.0) if world is World else me.get("air_density", 0.0)
	# Rooms on a station have their own air. A place with a background sound is one you can hear in.
	air_here = AudioMix.SEA_AIR if aboard >= 0 or room_air or _bed != "" else sky
	for id: int in ships:
		var s := ships[id]
		if _game:
			s.global_transform = _game.call("transform_of", id)
		if id == aboard:
			s.set_own(_dict(me, "own_ship"), _dict(me, "pilot"))
		s.hear(dt, id == aboard, air_here)
	if ships.has(aboard):
		play_music(cues.moved(dt, ships[aboard]._state.get("pose", {})))
	for part in parts:
		part.hear(dt, me)
	_hear_place(dt)
	_shape_buses(dt)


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
	_level("Effects_duck", -5.0 if _speaker.playing else 0.0, k)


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
			elif pair[0] == "Effects":
				AudioServer.add_bus_effect(i, AudioEffectAmplify.new()) # ducks under speech
	if AudioServer.get_bus_effect_count(0) == 0:
		var limit := AudioEffectHardLimiter.new()
		limit.ceiling_db = -1.0
		AudioServer.add_bus_effect(0, limit)


func _cut(bus: String, hz: float, k: float) -> void:
	var f: AudioEffectFilter = AudioServer.get_bus_effect(AudioServer.get_bus_index(bus), 0)
	f.cutoff_hz = lerpf(f.cutoff_hz, hz, k)


func _level(bus: String, db: float, k: float) -> void:
	if bus == "Effects_duck": # the bus volume itself belongs to the player's settings
		var a: AudioEffectAmplify = AudioServer.get_bus_effect(AudioServer.get_bus_index("Effects"), 0)
		a.volume_db = lerpf(a.volume_db, db, k)
		return
	var i := AudioServer.get_bus_index(bus)
	AudioServer.set_bus_volume_db(i, lerpf(AudioServer.get_bus_volume_db(i), db, k))


func _on_spawned(id: int, info: Dictionary) -> void:
	_on_despawned(id)
	if info.get("kind", {}).get("type") == "Ship":
		var s := ShipSound.new()
		s.director = self
		add_child(s)
		ships[id] = s


func _on_despawned(id: int) -> void:
	if ships.has(id):
		ships[id].queue_free()
		ships.erase(id)


func _on_state(id: int, state: Dictionary) -> void:
	if ships.has(id):
		ships[id].set_state(state)


func _next_speech() -> void:
	if not _speech.is_empty():
		var id: String = _speech.pop_front()
		_speaker.stream = SoundBank.shared().stream(id)
		_speaker.volume_db = SoundBank.shared().items[id]["gain"]
		_speaker.play()


func _start(p: Node, id: String, extra_db: float, pitch: float) -> void:
	var s := SoundBank.shared().stream(id)
	if s == null:
		return
	var item := SoundBank.shared().items[id]
	p.stream = s
	p.bus = item["bus"]
	p.volume_db = float(item["gain"]) + extra_db
	p.pitch_scale = pitch
	p.play()
	if item.has("caption"):
		captioned.emit(CAPTIONS.get(item["caption"], ""))


## A player that has finished, or the one closest to finishing once the limit is reached.
func _free(pool: Array) -> Node:
	var best: Node = null
	for p: Node in pool:
		if not p.playing:
			return p
		if best == null or p.get_playback_position() > best.get_playback_position():
			best = p
	return best if pool.size() >= ONE_SHOTS else null


func _new_player(bus: String) -> AudioStreamPlayer:
	var p := AudioStreamPlayer.new()
	p.bus = bus
	add_child(p)
	return p


static func _dict(from: Dictionary, key: String) -> Dictionary:
	return from[key] if from.get(key) is Dictionary else {}
