class_name MusicCues
extends RefCounted
## Decides when music plays. It never loops and never fills silence: these moments are the whole list.
##
## | Moment          | When                                                        | Plays              |
## |---|---|---|
## | leave_corrin    | your ship gets clear of Corrin Ring                         | music/corrin       |
## | reach_vantry    | Vantry comes near on the way down, or its tower clears you  | music/oru          |
## | return_corrin   | Corrin Ring clears you to land after you have been away     | music/corrin_short |
## | paid            | a job is finished                                           | the short ending of the theme for where you are |

const CLEAR_OF_RING := 900.0
const NEAR_VANTRY := 6000.0
const ON_PAD := 500.0
const RING := [5, 6]
## Faster than this no ship flies near a port: the game has put it there. Metres a second.
const FLIGHT := 3000.0
const VANTRY := 7
## Seconds before the same music, and before any music, may play again.
const SAME_GAP := 1500.0
const ANY_GAP := 100.0

var place := ""
var _was_at_ring := false
var _been_away := false
var _body := -1
var _pos := Vector3.INF
var _clock := 0.0
var _last_any := -INF
var _last: Dictionary[String, float] = {}


## Your ship's pose, as the game sends it, while you are aboard. Returns a sound id, or "".
func moved(dt: float, pose: Dictionary) -> String:
	_clock += dt
	if pose.is_empty():
		return ""
	var frame: Variant = pose.get("frame")
	var body: int = int(frame.get("value", -1)) if frame is Dictionary and frame.get("type") == "Body" else -1
	var pos: Vector3 = ShipSound._axes(pose.get("pos"))
	var at_ring: bool = body in RING and pos.length() < CLEAR_OF_RING
	var flew: bool = body == _body and pos.distance_to(_pos) < FLIGHT * maxf(dt, 0.2)
	_body = body
	_pos = pos
	if at_ring:
		_was_at_ring = true
		place = "corrin"
	elif _was_at_ring:
		_was_at_ring = false
		_been_away = true
		place = ""
		return _cue("music/corrin") if flew else ""
	elif body == VANTRY and pos.length() < NEAR_VANTRY and place != "vantry":
		place = "vantry"
		return _cue("music/oru") if flew or pos.length() > ON_PAD else ""
	return ""


func cleared(station: int) -> String:
	if station == VANTRY and place != "vantry":
		place = "vantry"
		return _cue("music/oru")
	if station in RING and _been_away:
		_been_away = false
		return _cue("music/corrin_short")
	return ""


func paid() -> String:
	return _cue("music/oru_short" if place == "vantry" else "music/corrin_short")


func _cue(id: String) -> String:
	if _clock - _last_any < ANY_GAP or _clock - _last.get(id, -INF) < SAME_GAP:
		return ""
	_last_any = _clock
	_last[id] = _clock
	return id
