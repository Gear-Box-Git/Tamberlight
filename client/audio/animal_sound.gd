class_name AnimalSound
extends SoundPart
## What wild animals say and do. `AnimalsRoot.did` tells of what belongs to a moment in a movement, such as jaws
## closing. Pain and death have no such moment, so they are heard when the server tells of them.

## By kind and what it did. The hunter's one "voice" is a warning when it threatens and a call otherwise.
const DID: Dictionary[String, String] = {
	"cave_crab click": "crab_click", "cave_crab hit": "crab_pinch", "cave_crab shell_down": "crab_tuck", "cave_crab ground": "crab_tuck",
	"dune_grazer voice": "grazer_call", "dune_grazer look": "grazer_snort", "dune_grazer front_down": "grazer_snort",
	"dune_grazer ground": "grazer_down",
	"gas_drifter voice": "drifter_call", "gas_drifter gas": "drifter_gas", "gas_drifter limp": "drifter_gas",
	"ice_eel jaw_open": "eel_threat", "ice_eel hit": "eel_bite",
	"pack_hunter voice": "hunter_call", "pack_hunter hit": "hunter_bite", "pack_hunter ground": "hunter_down",
	"sill_giant voice": "giant_call", "sill_giant ice_falls": "giant_ice"}
const PAIN: Dictionary[String, String] = {
	"cave_crab": "crab_hurt", "dune_grazer": "grazer_hurt", "gas_drifter": "drifter_hurt", "ice_eel": "eel_hurt", "pack_hunter": "hunter_hurt"}
## One animal cries out no more often than this, however fast it is shot, seconds.
const CRY := 0.45
## Animals of a kind do not all speak at one moment, and a herd that keeps an eye on you snorts only now and then, seconds.
const HERD := 0.12
const SNORT := 7.0

## An AnimalsRoot. Not named as one: it needs the Game autoload, without which no sound test would load.
var _wild: Node3D
var _acts: Dictionary[int, String] = {}
var _cried: Dictionary[int, float] = {}
var _last: Dictionary[String, float] = {}
var _now := 0.0


func forget() -> void:
	_acts.clear()
	_cried.clear()
	_last.clear()


func hear(dt: float, _me: Dictionary) -> void:
	_now += dt
	if _wild == null:
		_wild = director.get_parent().get("animals")
		if _wild:
			_wild.connect("did", _did)


func on_event(e: Dictionary) -> void:
	if e.get("type") != "Animal" or e["value"]["type"] != "Act":
		return
	var id := int(e["value"]["id"])
	var act: String = e["value"]["act"]
	var was: String = _acts.get(id, "")
	_acts[id] = act
	# One already dead when it comes into view does not cry out again.
	if _wild == null or not _wild.animals.has(id) or float(e["value"]["act_for"]) > 1.0 or was == "Dead":
		return
	var a: Animal = _wild.animals[id]
	if act in ["Hurt", "Dead"] and PAIN.has(a.kind) and _now - _cried.get(id, -CRY) >= CRY:
		_cried[id] = _now
		director.play_at("animal/" + PAIN[a.kind], a.global_position, 0.0, 0.06)


func _did(kind: String, what: String, at: Vector3) -> void:
	var id: String = DID.get(kind + " " + what, "")
	if id == "" or kind == "ice_eel" and what == "jaw_open" and _act_at(kind, at) != "Threat":
		return
	if kind == "pack_hunter" and what == "voice" and _act_at(kind, at) == "Threat":
		id = "hunter_growl"
	var gap := SNORT if id == "grazer_snort" else HERD
	if _now - _last.get(id, -gap) < gap:
		return
	_last[id] = _now
	director.play_at("animal/" + id, at, 0.0, 0.07)


func _act_at(kind: String, at: Vector3) -> String:
	for id: int in _wild.animals:
		if _wild.animals[id].kind == kind and _wild.animals[id].global_position.is_equal_approx(at):
			return _acts.get(id, "")
	return ""
