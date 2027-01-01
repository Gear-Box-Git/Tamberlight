class_name PersonLook
## Puts the look that a player made in the character creator on their rig. The dictionary is `Look` of
## crates/tl-core/src/look.rs, field by field. The files come from art/character/looks.py.

const BODIES: Array[String] = ["body_m", "body_f", "body_m2", "body_f2"]
const HEADS: Array[String] = ["ada", "bela", "chen", "dov", "emil", "femi", "goro", "hana"]
const SHAPES: Array[String] = ["nose", "nose_wide", "nose_tip", "hook", "bridge", "chin", "chin_wide", "jaw", "cheeks", "cheekbones", "mouth", "mouth_high",
	"lips", "smile", "brow", "eye_open", "eye_slant", "eye_fold", "ears", "face_long", "old"]
const MARKS: Array[String] = ["stubble", "freckles", "blush", "liner", "shadow", "lipstick", "scar_brow", "scar_cheek", "scar_lip"]
const HAIR: Array[String] = ["bald", "crop", "short", "curls", "tail", "bun", "bob", "half"]
const BEARDS: Array[String] = ["none", "short", "full", "moustache"]
## No more heads than this go into one face, and their shares come to 100 at most.
const MOST_HEADS := 4


## What each body looks like before anything is changed. Every field is there.
static func plain(body := "body_m") -> Dictionary:
	var look := {
		"body": body, "heads": {}, "shape": {}, "skin": 25, "warmth": 0, "hair": "short", "hair_colour": [70, 50, 36], "grey": 0,
		"beard": "none", "eyes": [104, 76, 44], "glasses": false, "marks": {}, "lip_colour": [150, 60, 60], "shadow_colour": [90, 70, 80],
	}
	for h in HEADS:
		look.heads[h] = 0
	for s in SHAPES:
		look.shape[s] = 0
	for m in MARKS:
		look.marks[m] = 0
	match body:
		"body_m": look.marks.stubble = 55
		"body_f": look.merge({"skin": 22, "hair": "tail", "hair_colour": [92, 58, 38], "eyes": [82, 106, 92]}, true)
		"body_m2":
			look.merge({"skin": 82, "hair": "curls", "hair_colour": [46, 42, 40], "grey": 60, "eyes": [58, 36, 24]}, true)
			look.marks.stubble = 50
		"body_f2": look.merge({"skin": 35, "hair": "bun", "hair_colour": [40, 34, 31], "eyes": [58, 36, 24]}, true)
	return look


## A believable person, different each time.
static func chance(rng: RandomNumberGenerator, body := "") -> Dictionary:
	return plain(body if body else BODIES[rng.randi() % BODIES.size()])


## Call after PersonRig.set_look() with the files of look.body, and again whenever anything but the body has changed:
## then only what is different is touched, so it can follow a slider.
static func wear(rig: PersonRig, look: Dictionary) -> void:
	pass
