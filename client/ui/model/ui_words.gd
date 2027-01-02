class_name UiWords
extends RefCounted
## Plain words and number formats. All player-facing wording that is not on a fixed label.

const REFUSALS := {
	"TooFar": "You are too far away.",
	"Busy": "Not right now. Someone else may be using it, or you are in the middle of something.",
	"NotAllowed": "You are not allowed to do that.",
	"NotEnoughMoney": "You do not have enough credits.",
	"NoSpace": "There is no room there.",
	"Gone": "That is no longer here.",
	"PriceMoved": "The price has changed. Look again.",
	"Invalid": "That did not work.",
	"NoFuel": "There is not enough fuel for that trip.",
	"NoHangar": "No ship of yours is in a hangar here. Call one at a ship desk first.",
}
## Why money was not sent.
const PAY := {
	"TooFar": "Walk up to them first. You have to be close enough to talk.",
	"Gone": "They are not here any more.",
	"NotAllowed": "You cannot send that. Finish your first job first. Until you have finished ten, you can give away 1,000 credits a day. A student cannot pay their mentor.",
	"Busy": "That was a lot in one minute. Wait a moment, then try again.",
	"Invalid": "You cannot send money to them.",
}
const OUTSIDE := {
	"safe": ["Air here is safe", ""], "thin": ["Air here is thin", "attention"],
	"none": ["No air here", "attention"], "bad": ["Air here is not fit to breathe", "danger"],
}
## Why the Wick drive will not light. See UiState.wick.
## Why a job ended without being done, as tl_core::msg::JobLoss.
const JOB_LOST := {
	"TimeUp": "The time ran out",
	"Failed": "What it was for is lost",
	"CargoLost": "Its cargo is lost",
}
const WICK := {
	"fight": "You were in a fight less than 90 seconds ago",
	"net": "A net is holding the ship",
	"tether": "A tether is holding the ship",
	"harbour": "Too near the station, fly 10 km out",
	"broken": "The long drive is damaged",
	"too_deep": "Too near a moon or its air, climb away",
	"too_fast": "Too fast. Travel mode slows the ship for you",
	"strayed": "Too far from where you plotted, plot it again",
	"too_heavy": "Heavier than when you plotted, plot it again",
	"no_glass": "Not enough lampglass",
	"resting": "The drive is resting",
	"damped": "Another ship's damper put it out",
}
## How each maker's Wick burns, while the pilot tends it. See docs/WICK_DRIVE.md.
const TEMPER := {
	"Steady": "A steady flame that wanders a little",
	"Breathes": "The ring swells and shrinks",
	"Kicks": "Still, and then it kicks",
	"Races": "Quick, in a figure of eight",
	"Turns": "It goes round and round, evenly",
	"Heavy": "Slow to answer, so lead it",
	"TwoMinds": "Two drives that take turns",
}
## The most glass that tending saves, as in tl_flight::wick::SAVES.
const TENDED_SAVES := 0.2
## Degrees off the nose that a damper reaches, as in tl_flight::damper::CONE.
const DAMPER_CONE := 20.0
## What became of a ship that our damper had hold of.
const DAMPED := {
	"Damped": ["Her Wick is out. She is not going anywhere", "good"],
	"Short": ["You pulled her out short. Her ember leads to her", "good"],
	"Crossed": ["She held on and got across", "attention"],
}
## Why a damper will not come on.
const DAMPER := {
	"NotAllowed": "Only the pilot can use the damper",
	"Busy": "Push off from the dock, or end the burn you are in, first",
	"Invalid": "This ship has no damper",
}
## Why we cannot fly along with another ship.
const FLY_ALONG := {
	"TooFar": "Fly closer first, within 2 km of them",
	"Busy": "Too late for that, or your own ship is docked or in a burn",
	"NotAllowed": "Only with friends, your party or your company, from the pilot's seat",
	"NoFuel": "One of the two ships has not enough fuel for the trip at the pace of the slower one",
	"NoSpace": "There is no clear way beside them. Move your ship and try again",
	"Invalid": "They have no course of their own set just now",
	"Gone": "That ship is not in sight any more",
}
## Why a ship does not fly along after all, as tl_core::shell::ShellEnd: our own, and a friend's with their name.
const SHELL_END := {
	"Fuel": ["You were left behind. Not enough fuel for the whole trip", "%s was left behind, short of fuel"],
	"NotReady": ["You were left behind. Be in travel mode with the heat panels open before they go", "%s was left behind, not in travel mode or with the heat panels shut"],
	"Broken": ["You were left behind. The drive, engines or heat panels are damaged", "%s was left behind with a damaged ship"],
	"Apart": ["You were left behind. Your ship was too far away or moving too fast", "%s was left behind, too far from you"],
	"Blocked": ["You were left behind. Something was in the way of your ship", "%s was left behind. Something was in their way"],
	"CalledOff": ["The trip you were to fly along on was called off", ""],
	"OnAlone": ["Your friend dropped out. You are flying on alone", ""],
}
## Refusals of a course mean something else than at a counter. How it was asked, then the refusal.
const COURSE := {
	"set_course": {
		"Busy": "Push off from the dock, or end the burn you are in, first",
		"NotAllowed": "Not enough fuel to get there. A pump in the hangar, at Vantry or at most outposts fills the tank",
		"NoSpace": "Something is in the way, fly clear of it first",
		"Invalid": "It is marked. Too close for a long burn, so fly there yourself",
	},
	"set_crossing": {
		"Busy": "Push off from the dock, or end the burn you are in, first",
		"NotAllowed": "Not enough lampglass to get there",
		"NoSpace": "Something is in the way, fly clear of it first",
		"Invalid": "No crossing from here to there",
	},
}
const JOB_ASKS := {"Busy": "Too many job requests at once. Wait a minute and try again."}
const MOST_JOBS := 3 ## as on the server
const JOB := {"Busy": "You have three jobs already. Finish one, or give one up, first."}
const HELMET := {"NotAllowed": "Your helmet stays on where the air is not safe"}
const BACK := {
	"Busy": "You were brought back a moment ago. It can be had again five minutes after the last time.",
	"NotAllowed": "Not while you are in a seat, holding a gun, in a fight, wanted or in prison.",
}
## Why a burn or its plan ended. See "burn_ended" in UiState.ship.
const BURN_ENDED := {
	"no_fuel": "No fuel", "broken": "The engines, the long drive or the heat panels failed", "air": "You met air",
	"dropped": "You left travel mode", "strayed": "The ship drifted too far, set it again on the map",
}
## News of your own suit: a tl_core SuitNews.
const SUIT := {
	"AirLow": ["Air is running low. Get back aboard", "attention"],
	"AirGone": ["The air is gone. Get inside now", "danger"],
	"BroughtBack": ["You were fetched and brought back aboard", "attention"],
}
const MODES := {"Work": "Space", "Travel": "Travel", "Air": "Air"}


## News of being brought back: the words and how they look.
static func back(news: Array) -> Array:
	match news[0]:
		"Wait": return ["Stand still for %d seconds and you will be brought back" % int(news[1]["seconds"]), ""]
		"Done":
			var fee := int(news[1]["fee"])
			return ["You were too far out, so you were fetched home. It cost %d credits" % fee if fee > 0 else "You are back", "good"]
	return ["You moved or were disturbed, so you were not brought back", "attention"]


## Someone who came or went.
static func came(news: Dictionary) -> String:
	match news["change"]:
		"Left": return "%s left" % news["name"]
		"Lost": return "%s lost the connection" % news["name"]
	for p: Dictionary in news["players"]:
		if p["name"] == news["name"] and p["hangar"] != null:
			return "%s joined. Their ship is in hangar %d at Corrin Ring" % [p["name"], int(p["hangar"]) + 1]
	return "%s joined" % news["name"]


## Everyone who is playing, for the menu.
static func who_is_here(players: Array) -> String:
	return "Playing now: " + ", ".join(players.map(func(p: Dictionary) -> String:
		return p["name"] if p["hangar"] == null else "%s (hangar %d)" % [p["name"], int(p["hangar"]) + 1]))


static func refusal(why: String) -> String:
	return REFUSALS.get(why, REFUSALS["Invalid"])


## What mentors earn, by its key.
const LOOKS := {
	"patch_first_lesson": "First lesson patch",
	"paint_training_stripes": "Training stripes paint",
	"jacket_instructor": "Instructor's jacket",
	"patch_still_flying": "Still flying patch",
	"paint_wingman_white": "Wingman white paint",
	"jacket_flight_school": "Flight school jacket",
}


## News of a lesson: [words, tone].
## What `tl-client` calls being in another copy of the world.
const ELSEWHERE := "In another copy of the world"

## Why somebody cannot come to the others yet.
const WHY_NOT := {
	"Busy": "has to land first, or finish a trade or work where they are",
	"Fighting": "has been in a fight",
	"Wanted": "is wanted by the law there",
	"Full": "does not fit: the others' copy is full",
}


## `waiting` is [[name, why]], empty once everybody is on the way.
static func called(waiting: Array) -> Array:
	if waiting.is_empty():
		return ["Your party is together in one copy of the world", "good"]
	var parts := PackedStringArray(waiting.map(func(w: Array) -> String: return "%s %s" % [w[0], WHY_NOT.get(w[1], "cannot come yet")]))
	return ["Not everyone can come yet. %s" % "; ".join(parts), ""]


static func lesson(news: Dictionary) -> Array:
	match news["type"]:
		"Began":
			return ["Your lesson with %s has begun. It counts after %d minutes" % [news["with"], news["minutes"]] if news["teaching"] else "%s is your mentor now. They cannot take money, cargo or ships from you" % news["with"], "good"]
		"NotYet":
			return ["You and %s have work to finish that one of you pays the other for. The lesson can begin after it" % news["with"], ""]
		"Counts":
			return ["Your lesson with %s counts now" % news["with"], "good"]
		"Over":
			if news["teaching"]:
				return ["Your lesson with %s is over%s" % [news["with"], "" if news["counted"] else ". It was too short to count"], ""]
			return ["Your lesson with %s is over. %s" % [news["with"], "Say what you thought of it under Friends and party" if news["counted"] else "You can ask for a mentor again there"], ""]
		"Earned":
			return ["You earned something for teaching: %s" % LOOKS.get(news["look"], news["look"]), "good"]
	return ["", ""]


## News of a ship that is not flown by its owner: [words, tone].
static func loan(news: Dictionary) -> Array:
	if news["type"] == "Over":
		return ["%s wants their ship back. Land within %d minutes, or it is towed to a port and you pay for it" % [news["owner"], news["minutes"]], "attention"]
	return ["Your ship was towed to a port. Nobody brought it back in time" if news["yours"] else "%s's ship was towed to a port, with you in it" % news["owner"], "attention"]


const ASKED := {
	"Friend": "would like to be friends",
	"Party": "asks you to join their party",
	"Link": "asks your party to join up with theirs",
	"Company": "asks you to join their company",
}


static func is_refusal(text: String) -> bool:
	return text in REFUSALS.values() or text in [JOB["Busy"], JOB_ASKS["Busy"]]


## The same words the recorded voices say, copied from data/dialogue/tower.ron, which is outside
## the Godot project. A test compares the two, so they cannot drift apart.
const TOWER := {
	"corrin": {
		"Cleared": "You are clear. Pad {pad}. Follow the lights.",
		"Queue": "All pads are full. You are number {place} in the queue. Please hold where you are.",
		"TooFast": "You are coming in too fast. Slow down, please, or go round.",
		"Landed": "You are down. Welcome to Corrin Ring.",
		"Fined": "You landed without asking. That is a fine. Do call next time.",
	},
	"picket": {
		"Cleared": "Picket 9. The arm is yours. Come in slowly, right side to us.",
		"Queue": "The arm is taken. You are number {place}. Hold well off.",
		"TooFast": "Too fast. Slow down or turn away.",
		"Landed": "You are fast to the arm. Open up when you are ready.",
		"Fined": "You docked without asking. That is a fine.",
	},
	"port": {
		"Cleared": "You are cleared for pad {pad}. The lights are on, come on in.",
		"Queue": "Nothing is free just now. You are number {place} in line. Hold where you are.",
		"TooFast": "Easy, you are coming in too fast. Slow down or go round.",
		"Landed": "Good landing. Welcome aboard.",
	},
	"vantry": {
		"Cleared": "You're clear for pad {pad}. Follow the lights, and mind the wind.",
		"Queue": "Full house down here. You're number {place} in the queue. Hold where you are.",
		"TooFast": "Too fast! Slow down or go round again, the canyon isn't going anywhere.",
		"Landed": "And you're down. Welcome to Vantry.",
		"Fined": "You never called, so that's a fine. Say hello next time, it's cheaper.",
	},
}
## Why a tower turns a ship away for good, by station.
const TOO_BIG := {
	"corrin": "Your ship is too big for the hangars here. Stop outside the ring.",
	"vantry": "Your ship is too big for the pads here. Land on open ground outside the town.",
	"picket": "Your ship cannot dock here.",
	"port": "Your ship is too big for the hangars here. Stop outside.",
}
## Which tower's words a station's are. All others share one voice, "port".
const TOWER_OF := {5: "corrin", 6: "corrin", 7: "vantry", 51: "picket"}
const TOWER_NAMES := {5: "Corrin tower", 6: "Corrin tower", 7: "Vantry tower", 51: "Picket 9", 49: "Refinery tower", 50: "Bastion tower", 52: "Lantern tower",
	55: "Shell tower", 56: "Stackhouse tower", 57: "Odd Lot tower", 59: "Burrow tower"}


static func tower_name(station: int) -> String:
	return TOWER_NAMES.get(station, "Port tower")


## `line` is a tl_core TowerLine, such as "Landed" or {"type": "Cleared", "pad": 14}.
static func tower(station: int, line: Variant) -> String:
	var v := UiGameLink.variant(line)
	var text: String = TOWER[TOWER_OF.get(station, "port")].get(v[0], "")
	var facts := {}
	for k in ["pad", "place"]:
		if v[1] is Dictionary and v[1].has(k):
			facts[k] = int(v[1][k]) + (1 if k == "pad" else 0) # pads count from 0, their signs from 1
	return text.format(facts)


static func number(n: float) -> String:
	var s := str(absi(roundi(n)))
	var out := ""
	while s.length() > 3:
		out = "," + s.right(3) + out
		s = s.left(-3)
	return ("-" if roundi(n) < 0 else "") + s + out


static func credits(n: int) -> String:
	return "1 credit" if n == 1 else "%s credits" % number(n)


static func distance(m: float) -> String:
	if m < 1000.0: return "%d m" % roundi(m)
	if m < 9950.0: return "%.1f km" % (m / 1000.0)
	return "%s km" % number(m / 1000.0)


static func weight(kg: float) -> String:
	if kg < 1000.0: return "%d kg" % roundi(kg)
	var t := kg / 1000.0
	return "1 tonne" if is_equal_approx(t, 1.0) else "%s tonnes" % (number(t) if t >= 10.0 or is_equal_approx(t, roundf(t)) else "%.1f" % t)


static func glass(kg: float) -> String:
	return "%s kg" % number(ceilf(kg))


## A ship by the name the radar has for it, if it has one.
static func ship_named(s: UiState, id: int, first := false) -> String:
	for c: Dictionary in s.combat.get("contacts", []):
		if c["id"] == id and str(c.get("name", "")) != "":
			return c["name"]
	return "A ship" if first else "a ship"


## News of a burn that we share: [words, tone], or nothing when there is nothing to say.
static func shell(news: Array) -> Array:
	if news[0] != "Left":
		return []
	var said: Array = SHELL_END.get(str(news[1]["why"]), ["", ""])
	var who: Variant = news[1].get("who")
	var words := str(said[0]) if who == null else (str(said[1]) % who if said[1] != "" else "")
	return [words, "attention"] if words != "" else []


static func wick_trouble(w: Dictionary) -> String:
	var why := str(w.get("trouble", ""))
	if why == "": return ""
	var text: String = WICK.get(why, "The Wick will not light")
	return "%s, %s" % [text, time_left(w["rest_s"])] if why == "resting" and w.get("rest_s") != null else text


## "1st", "2nd", "11th", "23rd"
static func ordinal(n: int) -> String:
	var end := "th"
	if n % 100 < 11 or n % 100 > 13:
		end = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
	return "%d%s" % [n, end]


## "1 crate", "3 crates"
static func crates(n: int, what := "crate") -> String:
	var more := "es" if what.ends_with("ch") or what.ends_with("x") else "s"
	return "%s %s%s" % [number(n), what, "" if n == 1 else more]


static func ago(minutes_old: float) -> String:
	if minutes_old < 1.0: return "Just now"
	if minutes_old < 90.0: return "%d min ago" % roundi(minutes_old)
	return "%s ago" % (crates(roundi(minutes_old / 60.0), "hour") if minutes_old < 2160.0 else crates(roundi(minutes_old / 1440.0), "day"))


## "a, b and c"
static func list(names: Array) -> String:
	return "" if names.is_empty() else str(names[0]) if names.size() == 1 else ", ".join(names.slice(0, -1)) + " and " + str(names[-1])


## [number, unit]
static func speed(mps: float) -> Array:
	if absf(mps) < 9999.5: return [number(mps), "m/s"]
	return ["%.1f" % (mps / 1000.0) if absf(mps) < 99950.0 else number(mps / 1000.0), "km/s"]


static func height(m: float) -> Array:
	if m < 9999.5: return [number(m), "m above ground"]
	return [number(m / 1000.0), "km above ground"]


static func percent(v: float) -> String:
	return "%d%%" % roundi(v * 100.0)


static func time_left(seconds: float) -> String:
	var s := maxi(0, ceili(seconds))
	return "%d s" % s if s < 60 else "%d:%02d" % [s / 60, s % 60]


static func minutes(m: float) -> String:
	return "%d min" % roundi(m) if m < 90.0 else "%.1f h" % (m / 60.0)


static func compass(deg: int) -> String:
	return {0: "N", 45: "NE", 90: "E", 135: "SE", 180: "S", 225: "SW", 270: "W", 315: "NW"}.get(posmod(deg, 360), str(posmod(deg, 360)))
