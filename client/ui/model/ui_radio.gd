class_name UiRadio
extends RefCounted
## Who can be talked and written to, and what each channel is called. A channel is written as the server
## has it: "Nearby", "Party", "Company" or {"type": "Radio", "value": 4}.

const MOST := 999


static func open(number: int) -> Dictionary:
	return {"type": "Radio", "value": number}


static func number() -> int:
	return int(UiSettings.shared().get_value("radio_number"))


## Everything that reaches somebody now, those near first.
static func channels(s: UiState) -> Array:
	var out: Array = ["Nearby"]
	if not s.crew.is_empty(): out.append("Party")
	if s.social.get("company") != null: out.append("Company")
	if number() > 0: out.append(open(number()))
	return out


## What the radio key talks on, or null when that reaches nobody.
static func chosen(s: UiState) -> Variant:
	var want: Variant = {"party": "Party", "company": "Company", "open": open(number())}[UiSettings.shared().get_value("radio_channel")]
	return want if want in channels(s) else null


## Why the radio key does nothing now.
static func why_not() -> String:
	return {"party": "You are not in a party", "company": "You are not in a company", "open": "Your open channel is switched off"}[UiSettings.shared().get_value("radio_channel")]


## As in "To party" and "(channel 4)". Empty for the radio of the game's own characters, which has no number.
static func words(channel: Variant) -> String:
	var read := UiGameLink.variant(channel)
	match read[0]:
		"Party", "Company", "Nearby": return read[0].to_lower()
		"Radio": return "channel %d" % int(read[1]["value"]) if read[1].has("value") else ""
	return ""


## The same for what Game.heard_on gives: a name, or a number as text.
static func heard(on: String) -> String:
	return words(open(int(on)) if on.is_valid_int() else on)
