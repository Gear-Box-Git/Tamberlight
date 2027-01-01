class_name FightWords
extends RefCounted
## Plain words for what the server says about fights and the law.

const MODES := {"Single": "Single shots", "Burst": "Short bursts", "Auto": "Automatic", "Charge": "Charged shots", "Hold": "Steady", "By hand": "Worked by hand"}
const ROUNDS := {"Standard": "Standard rounds", "HardTip": "Hard tip rounds", "Hot": "Hot rounds"}
const WORK := {"Dressing": "Dressing the wound", "HelpingUp": "Helping them up", "PatchingSuit": "Patching the suit",
	"Digging": "Digging", "Mending": "Mending", "Cooking": "Cooking"}
const LIMBS := ["head", "chest", "left_arm", "right_arm", "left_leg", "right_leg"]
## Points that open a counter: what `use` says, and the title of the screen.
const SHELVES := {
	"term_guns": ["Open the gun locker", "Gun locker"],
	"term_wardrobe": ["Open the wardrobe", "Wardrobe"],
	"term_gunsmith": ["Look at the guns", "Gunsmith"],
	"term_outfitter": ["Look at the suits", "Suits and armour"],
	"term_clinic": ["Buy medical supplies", "Port Clinic"],
}
## Counters that open as a suit locker even with nothing for sale.
const SUITS := ["term_wardrobe", "term_outfitter"]
const LABOUR := {"ore": "Dig ore", "weigh": "Weigh in your ore", "mend": "Mend it", "cook": "Cook for the block", "vent": "Work the vent loose"}
## The firing range: its door, the way out, and a lane, which says something else to whoever shoots there.
const RANGE := {
	"way_range": "Go to the firing range",
	"way_shop": "Leave the range",
	"term_lane": "Choose a gun to try",
}
const THREAT := {"Calm": "Calm", "Watch": "The guards are watchful", "Crackdown": "Crackdown", "Lockdown": "Lockdown"}


## What the computer's people call out. Robbers and the law have words of their own.
const SHOUTS := {
	"Found": [["Over there!", "We've got company!", "There they are!"], ["Drop the gun!", "Stop! Put it down!", "Hold it right there!"]],
	"Hurt": [["Agh! I'm hit!", "They got me!"], ["I'm hit!", "Taking fire!"]],
	"Loading": [["Reloading!", "I'm out! Cover me!"], ["Reloading!", "Cover me!"]],
	"Back": [["Fall back!", "Too hot here, I'm moving!"], ["Falling back!", "I need help here!"]],
	"Forward": [["Where did they go?", "Go round them!"], ["Moving up!", "I've lost sight of them. Moving!"]],
	"Halt": [["You there!"], ["You! Stand still!", "Inmate! Stop right there!", "Got you. Stay where you are!"]],
	"Who": [["Who's that?"], ["Who's there?", "What was that?", "Hello? Show yourself."]],
	"Lost": [["Gone."], ["Where did they go?", "Lost them.", "I know you are in here."]],
	"GiveUp": [["All right! All right! I give up!", "Don't shoot! I'm done!"], ["I give up!"]],
}


static func shout(what: String, robber: bool) -> String:
	return SHOUTS[what][0 if robber else 1].pick_random()


static func area(a: Dictionary) -> String:
	if a.get("threat") == null:
		return "%s. No law here" % a.get("name", "")
	return "%s. %s" % [a["name"], THREAT.get(a["threat"], "")]


static func law(r: Dictionary) -> String:
	if r.is_empty():
		return ""
	if r["wanted"]:
		return "wanted, %s on your head" % UiWords.number(r["bounty"])
	if r["fines"] > 0:
		return "%s in fines" % UiWords.number(r["fines"])
	return "clean"


## "AttemptedMurder" becomes "Attempted murder".
static func crime(name: String) -> String:
	var words := name.capitalize()
	return words.left(1) + words.substr(1).to_lower()


## Times are written one way everywhere: "33 s", "4:20".
static func minutes(seconds: float) -> String:
	return UiWords.time_left(seconds)


## "ostrell_medium_chest" becomes "Ostrell medium chest".
static func thing(id: String) -> String:
	var w := id.replace("_", " ")
	return w.left(1).to_upper() + w.substr(1)
