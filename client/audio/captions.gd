class_name SoundCaptions
extends RefCounted
## What the game says in words for someone who cannot hear: the sounds a player would act on, and where
## each comes from. Alarms have theirs in the sound bank, see AudioDirector.CAPTIONS. Ambience has none.

## Also for a sound with no place, such as one through your own hull. Without it only a sound somewhere out there counts.
const FLAT := 1
## Said when it starts, not again while it goes on.
const ONCE := 2
## Only when a part asks for it, for its sound also plays where it says nothing.
const ASKED := 4

## By sound id: words, flags. "*/name" is that sound of every engine maker, "step/" every step.
const SOUNDS := {
	"gun/pistol": ["Gunshots", 0], "gun/revolver": ["Gunshots", 0], "gun/short": ["Gunshots", 0], "gun/shotgun": ["Gunshots", 0],
	"gun/rifle": ["Gunshots", 0], "gun/lever_rifle": ["Gunshots", 0], "gun/long": ["Gunshots", 0], "gun/support": ["Gunshots", 0],
	"gun/launcher": ["Gunshots", 0], "gun/beam": ["Gunshots", 0], "gun/rail": ["Gunshots", 0], "gun/torch": ["A torch blade", 0],
	"gun/far": ["Distant gunfire", 0], "gun/pass": ["A shot goes past", 0],
	"gun/mag_out": ["Someone reloading", 0], "gun/pistol_out": ["Someone reloading", 0], "gun/open": ["Someone reloading", 0],
	"melee/swing": ["A swing close by", 0], "melee/throw": ["Something thrown", 0],
	"throw/bounce": ["Something thrown", 0], "throw/stick": ["Something thrown", 0],
	"blast/frag": ["Explosion", 0], "blast/flash": ["Flash grenade", 0], "blast/pulse": ["Pulse blast", 0],
	"blast/smoke": ["Smoke hissing", 0], "blast/foam": ["Foam bursting", 0],
	"law/hail": ["A marshal calls to stop", FLAT],
	"step/": ["Footsteps", ASKED],
	"door/ship_open": ["Door opens", 0], "door/ship_close": ["Door shuts", FLAT], "door/shop": ["A door", 0],
	"door/airlock": ["Airlock door", 0], "door/ramp_loop": ["Ramp moving", ONCE], "door/hangar_loop": ["Hangar doors moving", ONCE],
	"lock/pump": ["Airlock pumping", ONCE], "lock/rush": ["Air rushing out", FLAT],
	"cabin/leak": ["Air is leaking", 0], "cabin/fire": ["Fire burning", 0],
	"cabin/runaway": ["Reactor out of control", FLAT], "cabin/lock": ["Missile lock", FLAT], "cabin/breech": ["Torpedo loaded", FLAT],
	"cabin/shield_down": ["Shields failing", FLAT], "cabin/shield_up": ["Shields back", FLAT],
	"combat/gun": ["Ship guns", 0], "combat/beam": ["Ship guns", 0], "combat/missile_launch": ["Missile launched", 0],
	"combat/hull_hit": ["Hull hit", FLAT], "combat/shield_hit": ["Shield hit", FLAT], "combat/blast": ["Explosion", FLAT],
	"combat/fuse": ["Electrics crackling", FLAT],
	"knock/hard": ["Heavy knock on the hull", FLAT], "knock/scrape": ["Hull scraping", FLAT],
	"engine/misfire": ["Engine misfiring", FLAT], "engine/grind": ["Engine grinding", FLAT | ONCE],
	"*/engine_out_near": ["Ship engines", ONCE], "*/lift_out": ["Ship engines", ONCE],
	"weather/storm": ["Storm wind", FLAT | ONCE],
	"wick/down": ["Systems shutting down", FLAT], "wick/snuffed": ["Wick drive goes out", FLAT],
	"wick/strain": ["Flame knocking on glass", FLAT],
	"crate/bump": ["Cargo knocked", 0],
	"tool/cutter": ["Cutting at a door", ASKED],
	"animal/hunter_growl": ["Growling", 0], "animal/hunter_call": ["Animal calling", 0], "animal/hunter_bite": ["Animal attacking", 0],
	"animal/eel_bite": ["Animal attacking", 0], "animal/crab_pinch": ["Animal attacking", 0],
	"animal/eel_threat": ["Teeth rattling", 0], "animal/crab_click": ["Something clicking", 0],
	"animal/grazer_snort": ["Animal snorting", 0], "animal/giant_call": ["A deep call", 0], "animal/giant_ice": ["Ice falling", 0],
	"animal/drifter_gas": ["Gas hissing", 0],
}
## Quieter at the ear than this is not said, decibels.
const FAINT := -36.0
## This near it is at you, and this far up or down it is above or below, metres and degrees.
const HERE := 1.2
const STEEP := 60.0
const ROUND: PackedStringArray = ["ahead", "ahead right", "right", "behind right", "behind", "behind left", "left", "ahead left"]


## Empty for a sound that is not described.
static func entry(id: String) -> Array:
	if SOUNDS.has(id):
		return SOUNDS[id]
	if id.begins_with("step/"):
		return SOUNDS["step/"]
	return SOUNDS.get("*/" + id.get_slice("/", 1), [])


## Where `at` is for someone looking as `ear` does: a word of ROUND, "above", "below", or nothing.
static func direction(ear: Transform3D, at: Vector3) -> String:
	var to := ear.basis.orthonormalized().inverse() * (at - ear.origin)
	if to.length() < HERE or not to.is_finite():
		return ""
	if absf(rad_to_deg(asin(clampf(to.y / to.length(), -1.0, 1.0)))) > STEEP:
		return "above" if to.y > 0.0 else "below"
	return ROUND[posmod(roundi(atan2(to.x, -to.z) / (TAU / 8.0)), 8)]
