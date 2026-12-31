class_name GunVoice
extends RefCounted
## Which recording a gun has when it fires, is worked and is loaded. `spec` is what `Game.gun` tells of it, or what the
## counter does; the counter writes the same words in small letters.

const SHOTS := {"pistol": "pistol", "shortgun": "short", "shotgun": "shotgun", "rifle": "rifle", "longgun": "long", "supportgun": "support", "launcher": "launcher", "blade": "torch"}
const MOMENTS := {"Empty": "gun/empty", "TooHot": "gun/hot", "LeverMoving": "gun/lever", "Jammed": "gun/jam",
	"MagazineOut": "gun/mag_out", "MagazineIn": "gun/mag_in", "Opened": "gun/open", "RoundIn": "gun/round_in", "Closed": "gun/close"}
const WORKED := {"pump": "gun/pump", "lever": "gun/work_lever", "bolt": "gun/turnbolt"}
## When the hand begins to work the gun after a shot, as a share of the time until it can fire again.
const WORKED_AT := 0.3


static func shot(spec: Dictionary) -> String:
	var energy := _word(spec, "energy")
	if energy == "beam" or energy == "rail":
		return "gun/" + energy
	var kind := _word(spec, "kind")
	if _word(spec, "ammo") == "long44": # Kettle & Pike's old fat round
		return "gun/revolver" if kind == "pistol" else "gun/lever_rifle"
	return "gun/" + SHOTS.get(kind, "rifle")


## The pump, lever or bolt that a hand works after each shot, or nothing.
static func worked(spec: Dictionary) -> String:
	var how: Variant = spec.get("works", spec.get("modes", [""]))
	return WORKED.get(str(how[0] if how is Array else how).to_lower(), "")


## The sound of what the server says a gun did, or nothing.
static func moment(event: String, spec: Dictionary) -> String:
	var pistol := _word(spec, "kind") == "pistol"
	match event:
		"MagazineOut" when pistol:
			return "gun/pistol_out"
		"MagazineIn" when pistol:
			return "gun/pistol_in"
		"RoundIn" when _word(spec, "ammo").begins_with("shell"):
			return "gun/shell_in"
		"ReloadDone", "Cleared":
			if worked(spec) != "":
				return worked(spec)
			match _word(spec, "feed"):
				"break": # shutting it was the end of loading it
					return "" if event == "ReloadDone" else "gun/close"
				"tube":
					return "gun/close"
			return "gun/slide" if pistol else "gun/bolt"
	return MOMENTS.get(event, "")


static func _word(spec: Dictionary, key: String) -> String:
	return str(spec.get(key, "")).to_lower()
