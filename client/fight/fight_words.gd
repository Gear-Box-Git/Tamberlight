class_name FightWords
extends RefCounted
## Plain words for what the server says about fights and the law.

const MODES := {"Single": "Single shots", "Burst": "Short bursts", "Auto": "Automatic", "Charge": "Charged shots", "Hold": "Steady", "By hand": "Worked by hand"}
const ROUNDS := {"Standard": "Standard rounds", "HardTip": "Hard tip rounds", "Hot": "Hot rounds"}
const WORK := {"Dressing": "Dressing the wound", "HelpingUp": "Helping them up", "PatchingSuit": "Patching the suit",
	"Digging": "Digging", "Mending": "Mending", "Cooking": "Cooking", "Eating": "Eating"}
## Where there is something hot to eat, as in data/body/needs.ron, and the rooms of ships without a stove.
const STOVES := ["term_galley", "term_kitchen", "term_kitchen_3", "galley", "term_mess_food", "term_food", "term_tea", "term_bar", "term_kettle"]
const TABLES := ["galley", "mess", "dining", "cabin", "bunk", "crew_room", "ready_room"]
const MEAL_PRICE := 15
const LIMBS := ["head", "chest", "left_arm", "right_arm", "left_leg", "right_leg"]
## Points that open a counter: what `use` says, and the title of the screen.
const SHELVES := {
	"term_guns": ["Open the gun locker", "Gun locker"],
	"term_wardrobe": ["Open the wardrobe", "Wardrobe"],
	"term_gunsmith": ["Look at the guns", "Gunsmith"],
	"term_outfitter": ["Look at the suits", "Suits and armour"],
	"term_clinic": ["Buy medical supplies", "Clinic"],
	"term_surgery": ["See the surgeon", "Surgery"],
	"term_heal": ["Buy medical supplies", "Clinic"],
	"term_treatment": ["See the doctor", "Treatment room"],
	"term_medical": ["Open the medical cupboard", "Medical cupboard"],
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
## What a level means, as data/law/law.ron has it. The tax is filled in from the server.
const MEANS := {
	"Calm": "Trade tax %d%%. Few guards and patrols, and the usual sentences.",
	"Watch": "Trade tax %d%%. More guards and patrols, and sentences a quarter longer.",
	"Crackdown": "Trade tax %d%%. Heavy guards, checkpoints for people and ships, and sentences half as long again.",
	"Lockdown": "Trade tax %d%%. Guards and patrols everywhere, and sentences doubled.",
}
## What a marshal can borrow.
const PATROL_SHIPS := {"stoat": "Stoat, one seat", "mastiff": "Mastiff gunship, for a crew"}
## Why the law stops someone.
const WHY := {
	"Goods": "Their scanner shows goods you may not carry.",
	"Checkpoint": "Checkpoint. They want to search you.",
	"Wanted": "You are wanted.",
	"Report": "You have been reported.",
}
## The ways to answer. "%s" is what it costs. "PayOwed" is "Pay" for someone wanted.
const ANSWERS := {
	"Pay": "Pay the %s fine and lose the goods",
	"PayOwed": "Pay the %s you owe",
	"Show": "Show them you carry nothing",
	"Talk": "Talk your way out",
	"Hide": "Say nothing, let them search",
	"GiveUp": "Give yourself up",
	"Run": "Run",
}


static func stopped_by(name: String) -> String:
	return "%s has stopped you" % (name if name != "" else "A guard")


## What walking off and keeping quiet come to.
static func stop_note(why: String, seconds: float) -> String:
	var silent := "you are refusing" if why in ["Wanted", "Report"] else "they search you"
	return "Walk 12 m off and you are running. Say nothing for %d s and %s." % [roundi(seconds), silent]


static func ship_note(seconds: float) -> String:
	return "Hold still until they are alongside. Fly on and you are running. Say nothing for %d s and they search the hold." % roundi(seconds)


static func stop_end(how: String, why: String, given_up: bool) -> String:
	match how:
		"Waved": return "All clear. On your way."
		"Fined": return "Paid. You owe nothing." if why in ["Wanted", "Report"] else "Fined. The goods are gone, and nothing is on record."
		"Caught": return "They found it. The goods are gone, and smuggling is on your record."
		"Ran": return "You ran. That is on your record."
	return "You give yourself up. Keep your hands where they are." if given_up else "The stop is over."


static func call_in(what: String, by: String, where: String) -> String:
	return "Marshals: %s by %s at %s" % [crime(what).to_lower(), by if by != "" else "someone", where]


static func called(what: String) -> String:
	return "%s call" % crime(what)


static func means(a: Dictionary) -> String:
	if not MEANS.has(a.get("threat")):
		return ""
	return MEANS[a["threat"]] % roundi(float(a.get("tax_bp", 0)) / 100.0)


static func ago(minutes: int) -> String:
	return "just now" if minutes < 1 else "%d min ago" % minutes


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


## What to say when somebody's record changes: [words, tone], with no words for nothing new. Breaking out,
## time served and what came of a stop have words of their own.
static func record_news(was: Dictionary, now: Dictionary) -> Array:
	if was.is_empty():
		return ["You are wanted, %s on your head" % UiWords.number(now["bounty"]), "danger"] if now["wanted"] else ["", ""]
	var known: Array = was["crimes"].map(func(c: Dictionary) -> int: return c["id"])
	var new: Array = now["crimes"].filter(func(c: Dictionary) -> bool: return not c["id"] in known and not c["crime"] in ["PrisonBreak", "Smuggling", "FleeingAStop"])
	if new.is_empty():
		return ["", ""]
	var what := "Reported for %s. " % crime(new[-1]["crime"]).to_lower()
	if now["wanted"]:
		return [what + "You are wanted, %s on your head" % UiWords.number(now["bounty"]), "danger"]
	return [what + "You owe %s in fines" % UiWords.number(now["fines"]), "attention"]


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
