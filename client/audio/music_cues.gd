class_name MusicCues
extends RefCounted
## Decides when music plays. It never loops and never fills silence: these moments are the whole list.
##
## | Moment           | When                                                                          | Plays |
## |---|---|---|
## | leave_corrin     | your ship gets clear of Corrin Ring                                           | music/corrin |
## | reach_vantry     | Vantry comes near on the way down, or its tower clears you                    | music/oru |
## | return_corrin    | Corrin Ring clears you to land after you have been away                       | music/corrin_short |
## | reach_sill       | your ship comes to the top of Sill's air                                      | music/sill |
## | reach_hale       | the same at Hale                                                              | music/hale |
## | reach_ondra      | she sinks to 250 km over Ondra, where the air begins to be felt               | music/ondra |
## | reach_grindstone | False Bottom, the port of the belt, comes near                                | music/grindstone |
## | reach_patience   | the wreck of the Patience comes near                                          | music/patience |
## | take_out         | for the first time in a session you fly a ship of this maker off the ground or out of a port yourself | music/maker_* |
## | paid             | a job or a story is finished                                                  | the short ending of the theme for where you are |
##
## What holds for all of them:
## - A place has its theme once for each time you get there from another place, not for going up and down again.
## - The same music waits SAME_GAP, and any music ANY_GAP. What comes too soon is dropped, never kept for later.
## - Where a place and a maker fall on one moment, which is leaving Corrin Ring, the place has it. The maker is
##   then heard the next time you take such a ship out.
## - Nothing starts in a fight or while a Wick drive has lights out. See AudioDirector._quiet.
## - Where the game puts a ship down somewhere else, as a test world does, nothing plays: only flying counts.

const CLEAR_OF_RING := 900.0
const RING := [5, 6]
## Faster than this no ship flies near a port: the game has put it there. Metres a second.
const FLIGHT := 3000.0
const ORU := 2
const VANTRY := 7
## Seconds before the same music, and before any music, may play again.
const SAME_GAP := 1500.0
const ANY_GAP := 100.0
## Where you come near something: `near` metres from `middle`, which is where it stands in the frame `frame`, or the
## middle of body `frame` if it has none. `star` is that body's place from the star, for a ship on a long burn or with
## a course set, which is measured from there. All from data/world; client/audio/tests/music_test.gd compares them.
const PLACES: Dictionary[String, Dictionary] = {
	"vantry": {"frame": ORU, "middle": [194688.88, 44947.47, 0.0], "near": 6000.0, "music": "music/oru"},
	"sill": {"frame": 3, "star": [3.874e8, -3.0e6, -2.49e7], "near": 201000.0, "music": "music/sill"},
	"hale": {"frame": 4, "star": [4.09e8, 3.0e6, -2.0e7], "near": 161000.0, "music": "music/hale"},
	"ondra": {"frame": 1, "star": [4.0e8, 0.0, 0.0], "near": 2250000.0, "music": "music/ondra"},
	"grindstone": {"frame": 58, "star": [414229200.0, 181800.0, -29774100.0], "near": 12000.0, "music": "music/grindstone"},
	"patience": {"frame": 65, "star": [422001200.0, -999900.0, -16001100.0], "near": 1500.0, "music": "music/patience"},
}
const RING_STAR := [3.946e8, 6.0e5, 2.7e6]
## Stations that do not turn, so that from beside one the way to the next is known: Odd Lot, next to the Patience.
const STILL := {57: [4.22e8, -1.0e6, -1.6e7]}
## The short ending for where you are, as Game.local_state has it in `here`. Anywhere else it is Corrin's.
const SHORT: Dictionary[String, String] = {"oru": "music/oru_short", "vantry": "music/oru_short", "sill": "music/sill_short", "hale": "music/hale_short",
	"ondra": "music/ondra_short", "grindstone": "music/grindstone_short", "patience": ""}
## Seconds a ship has to have stood before she takes off, and to be up before it counts. Neither a bounce nor a hop is a start.
const STOOD := 3.0
const UP := 5.0

## The last place come to. It stays until the next one, so that turning back is no new arrival.
var place := ""
## Where the game says you are, on foot too. "" in open space, or where nobody has said.
var here := ""
## No music may start now.
var quiet := false
var _been_away := false
var _clock := 0.0
var _last_any := -INF
var _last: Dictionary[String, float] = {}
var _makers: Array[String] = []
## The last pose: its frame, where in it, and how far off each place was, INF where that cannot be told.
var _body := -2
var _pos := []
var _ring := INF
var _far: Dictionary[String, float] = {}
var _stood := false
var _down := 0.0
var _up := 0.0


## Your ship's pose, as the game sends it, while you are aboard, or {}. Returns a sound id, or "".
## `maker` is who made the ship you are flying yourself, or "", and `down` whether she stands or is held at a dock.
func moved(dt: float, pose: Dictionary, maker := "", down := false) -> String:
	_clock += dt
	if pose.is_empty():
		_stood = false
		_down = 0.0
		return ""
	var frame: Variant = pose.get("frame")
	var body: int = int(frame.get("value", -1)) if frame is Dictionary and frame.get("type") == "Body" else -1
	var pos := _three(pose.get("pos"))
	var step := FLIGHT * maxf(dt, 0.2)
	var ring := _away(pos, body, RING_STAR) if not body in RING else _length(pos)
	var far: Dictionary[String, float] = {}
	var flew := body == _body and _gap(pos, _pos) < step or absf(ring - _ring) < step
	for name in PLACES:
		far[name] = _far_from(PLACES[name], pos, body)
		flew = flew or absf(far[name] - _far.get(name, INF)) < step
	var left := _takes_off(dt, maker, down, flew)
	var was_at_ring := _ring < CLEAR_OF_RING
	var before := _far
	_body = body
	_pos = pos
	_ring = ring
	_far = far
	if ring < CLEAR_OF_RING:
		place = "corrin"
		return ""
	if was_at_ring:
		_been_away = true
		place = ""
		left = _stood and flew and maker != ""
		_stood = false
		if flew:
			var id := _cue("music/corrin")
			return id if id != "" or not left else _made_by(maker)
	for name in PLACES:
		if far[name] < PLACES[name]["near"] and place != name:
			place = name
			# Nearer than it was, and by flying there.
			if absf(far[name] - before.get(name, INF)) < step:
				return _cue(PLACES[name]["music"])
			return ""
	return _made_by(maker) if left else ""


func cleared(station: int) -> String:
	if station == VANTRY and place != "vantry":
		place = "vantry"
		return _cue("music/oru")
	if station in RING and _been_away:
		_been_away = false
		return _cue("music/corrin_short")
	return ""


func paid() -> String:
	return _cue(SHORT.get(here if here != "" else place, "music/corrin_short"))


## True once, when the ship you fly has been up for a little after standing. At Corrin Ring it waits for her to get clear.
func _takes_off(dt: float, maker: String, down: bool, flew: bool) -> bool:
	if maker == "" or not flew:
		_stood = false
		_down = 0.0
	if maker == "":
		return false
	if down:
		_up = 0.0
		_down += dt
		_stood = _stood or _down >= STOOD
		return false
	_down = 0.0
	_up += dt
	if not _stood or _up < UP or _ring < CLEAR_OF_RING:
		return false
	_stood = false
	return true


func _made_by(maker: String) -> String:
	if maker in _makers:
		return ""
	var id := _cue("music/maker_%s" % maker)
	if id != "":
		_makers.append(maker)
	return id


func _cue(id: String) -> String:
	if id == "" or quiet or _clock - _last_any < ANY_GAP or _clock - _last.get(id, -INF) < SAME_GAP:
		return ""
	_last_any = _clock
	_last[id] = _clock
	return id


static func _far_from(at: Dictionary, pos: Array, body: int) -> float:
	if body == at["frame"]:
		return _gap(pos, at.get("middle", [0.0, 0.0, 0.0]))
	if at["frame"] == ORU:
		return _length(pos) if body == VANTRY else INF
	return _away(pos, body, at["star"])


## Metres from a ship measured from the star, or from a station that does not turn, to a point measured from the star.
static func _away(pos: Array, body: int, star: Array) -> float:
	if body == -1:
		return _gap(pos, star)
	var station: Array = STILL.get(body, [])
	for name in PLACES:
		if PLACES[name]["frame"] == body and body > VANTRY:
			station = PLACES[name]["star"]
	return INF if station.is_empty() else _gap([pos[0] + station[0], pos[1] + station[1], pos[2] + station[2]], star)


# Positions are kept as the game gives them: a Vector3 has too few digits for so far from the star.
static func _three(v: Variant) -> Array:
	return [v[0], v[1], v[2]] if v is Vector3 or v is Array and v.size() == 3 else [0.0, 0.0, 0.0]


static func _gap(a: Array, b: Array) -> float:
	return INF if b.is_empty() else _length([a[0] - b[0], a[1] - b[1], a[2] - b[2]])


static func _length(v: Array) -> float:
	return sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
