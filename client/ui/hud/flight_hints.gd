class_name UiFlightHints
extends RefCounted
## The next key to press while fighting, leaving, burning or landing, as prompts, and the dampeners'
## switch, which also says how it is set.

## Metres at which a raider is near enough to get ready for.
const FIGHT_FAR := 6000.0


static func dampeners(s: UiState) -> Array:
	if s.context != "pilot" and not (s.context == "foot" and s.person.get("stance", "") == "Float"):
		return []
	if s.context == "pilot" and s.ship.get("hull") != null and s.ship["hull"] <= 0.0:
		return [] # nothing to damp with
	return [_hint("dampeners", "Inertial dampeners %s" % ("on" if s.dampeners else "off"))]


## Out in a suit: how to hold on, get back and turn.
static func floating(s: UiState) -> Array:
	if s.context != "foot" or s.person.get("stance", "") != "Float":
		return []
	var out := []
	if not "grab" in UiActions.NOT_YET:
		out = [_hint("suit_home", "Fly back to the ship"), _hint("grab", "Hold on")]
		for p in out: p["hold"] = true
	return out + [_hint("foot_roll_left", "Roll left"), _hint("foot_roll_right", "Roll right")]


static func of(s: UiState, c: UiControls) -> Array:
	if s.context != "pilot" or c == null:
		return []
	if s.ship.get("burn_in") != null and not c.lift_engines:
		return [_hint("lift_engines", "Lift engines")]
	if s.ship.get("hull") != null and s.ship["hull"] <= 0.0:
		return [_hint("tower", "Call for a tow")]
	var flame := _flame(s, c)
	if not flame.is_empty():
		return flame
	match s.combat.get("clamp"):
		"ready": return [_hint("missile", "Clamp on to her")]
		"held": return [_hint("missile", "Let go of her")]
	var power := _power(s.combat)
	if not power.is_empty():
		return power
	if s.landing.get("state", "") == "cleared":
		return _leaving(s, c) if s.landing.get("leaving", false) else _landing(s, c)
	# The panel says to plot it again; this says where that is done.
	if s.wick.get("state", "") != "" and s.wick.get("trouble", "") in ["too_heavy", "strayed"]:
		return [_hint("wrist", "Plot it again on the map")]
	if s.wick.get("state", "") != "" and not s.wick.get("trouble", "") in ["", "too_fast"]:
		return [] # first what the trip panel says is wrong
	if s.burn.get("state", "") != "burning" and s.burn.get("no_room", false):
		return [_hint("push_forward", "Fly clear")]
	if s.burn.get("state", "") in ["align", "ready"] or s.wick.get("state", "") != "":
		return _burn(s, c)
	if s.burn.is_empty() and arriving(s) and not c.autoland and not s.landing.has("base"):
		return _arriving(s, c) + (_open_ground(s, c) if s.landing.get("state", "") == "open" else [])
	if s.landing.get("state", "") == "open":
		return _open_ground(s, c)
	return []


## The stick moves the flame now. With a mouse or a stick in hand that is plain; keys want naming. A
## damper comes before a fight's other keys: it has one minute to be of use.
static func _flame(s: UiState, c: UiControls) -> Array:
	if s.damper.get("on", false):
		return [_hint("damper", "Damper off")]
	if s.wick.get("flame") is Dictionary and str(s.wick.get("trouble", "")) == "":
		var f: Dictionary = s.wick["flame"]
		if c.device != "keys" or (f.get("in_hand", false) and not s.wick.get("damped") is Dictionary):
			return []
		return [_hint("pitch_up", "Flame up"), _hint("pitch_down", "Flame down"), _hint("yaw_left", "Flame left"), _hint("yaw_right", "Flame right")]
	if s.damper.get("prey") is Dictionary and s.damper["prey"].get("reaches", false) and s.wick.get("to", "") == "":
		return [_hint("damper", "Stop her crossing. The law calls it an attack")]
	return []


## At the moon or port you were going to, with no pad asked for yet.
static func arriving(s: UiState) -> bool:
	var to := s.destination if not s.destination.is_empty() else s.job_to
	return s.here != "" and s.here == to.get("at", "") and s.landing.get("state", "") in ["", "none", "open"]


## What comes after a long burn. The tower first: a pad gives the landing computer somewhere to go.
static func _arriving(s: UiState, c: UiControls) -> Array:
	var out := []
	if s.prompts.any(func(p: Dictionary) -> bool: return p.get("action", "") == "tower"):
		out.append(_hint("tower", "Call the tower for a pad"))
	if c.panels_open:
		out.append(_hint("panels", "Shut the heat panels"))
	if s.here in ["oru", "sill"] and c.flight_mode != "Air":
		out.append(_hint("flight_mode", "Air mode"))
	return out


## A fight is won or lost by where the power goes, and nothing else says so. Afterwards the long drive
## needs its share back.
static func _power(s: Dictionary) -> Array:
	if s.is_empty() or s["held"] or s["status"] != "Working" or not CombatHud.sets_power(s):
		return []
	var near: Array = CombatHud.hostile(s).filter(func(c: Dictionary) -> bool: return c["far"] < FIGHT_FAR)
	near += s["contacts"].filter(func(c: Dictionary) -> bool: return c["id"] == s["target"] and c["status"] == "Working" and c["far"] < FIGHT_FAR)
	if s.get("preset") == "Fight":
		return [_hint("fight_power", "Power back to work")] if CombatHud.hostile(s).is_empty() and near.is_empty() else []
	return [] if near.is_empty() else [_hint("fight_power", "Power to guns and shields")]


static func _leaving(s: UiState, c: UiControls) -> Array:
	if s.landing.get("dock", false):
		return [_hint("push_left", "Push away")] # the door is on her right
	if float(s.landing.get("distance", 0.0)) > 60.0:
		return [_hint("gear", "Landing gear up")] if c.gear_down else []
	if not c.lift_engines:
		return [_hint("lift_engines", "Lift engines")]
	if float(s.landing.get("door_s", 0.0)) > 0.0:
		return [_hint("push_up", "Rise a little")]
	return [_hint("push_up", "Rise a little"), _hint("push_forward", "Fly out slowly")]


static func _burn(s: UiState, c: UiControls) -> Array:
	var out := []
	if float(s.ship.get("panels", 1.0)) < 0.01 and not c.panels_open and not s.ship.get("panels_lost", false):
		out.append(_hint("panels", "Open the heat panels"))
	if c.flight_mode != "Travel":
		out.append(_hint("flight_mode", "Travel mode"))
	elif c.throttle < 0.6 and not s.burn.get("waits", false):
		out.append(_hint("throttle_up", "Engines to full"))
	return out


static func _landing(s: UiState, c: UiControls) -> Array:
	if s.landing.get("dock", false):
		return [] if c.autoland else [_hint("autoland", "Dock for me")]
	var out := []
	if c.panels_open:
		out.append(_hint("panels", "Shut the heat panels"))
	if c.flight_mode != "Air":
		out.append(_hint("flight_mode", "Air mode"))
	elif not c.autoland:
		out.append(_hint("autoland", "Land for me"))
	if c.autoland:
		out.push_front(_hint("autoland", "Landing by itself. Take over"))
	if not c.gear_down and not s.ship.get("gear_lost", false):
		out.append(_hint("gear", "Landing gear"))
	return out


## Over a moon with no pad to go to. Not while climbing away from one.
static func _open_ground(s: UiState, c: UiControls) -> Array:
	if c.autoland:
		return [_hint("autoland", "Landing by itself. Take over")]
	if s.ship.get("climb") != null and s.ship["climb"] > 5.0:
		return []
	return [_hint("autoland", "Land at %s" % s.landing["base"] if s.landing.has("base") else "Land on open ground")]


static func _hint(action: String, text: String) -> Dictionary:
	return {"action": action, "text": text}
