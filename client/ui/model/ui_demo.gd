class_name UiDemo
extends RefCounted
## A fake game for captures, tests and working on the interface alone. Never used once a
## real Game node is present. Numbers follow the artifact pictures where they agree with
## the style guide's decisions.


static func fill(s: UiState, scene := "foot") -> void:
	s.take({
		"context": "foot", "connected": true, "ping_ms": 34, "clock": "14:22", "place": "Corrin Ring",
		"player_name": "Sam", "heading": 212.0, "money": 8450, "law": "clean", "here": "corrin", "route": "oru",
		"money_log": [
			{"text": "Port Clinic, Vantry", "amount": 1450, "when": "13:58"},
			{"text": "Fuel at Corrin Ring", "amount": -310, "when": "12:40"},
			{"text": "Landing fee, Vantry", "amount": -40, "when": "12:02"},
		],
		"person": {"health": 0.92, "air": 1.0, "outside": "safe", "helmet": false, "temperature": 294.0,
			"limbs": {"head": 1.0, "chest": 1.0, "left_arm": 1.0, "right_arm": 0.7, "left_leg": 1.0, "right_leg": 1.0}},
		"ship": tern(), "radar": [
			{"name": "Little Mercy", "tone": "good", "x": 900.0, "y": 500.0},
			{"name": "Ari", "tone": "good", "x": -1000.0, "y": 300.0},
			{"name": "Unknown", "tone": "attention", "x": 100.0, "y": 1500.0}],
		"crew": [
			{"name": "Sam", "where": "Tern 117, hold", "doing": "Loading crates", "online": true, "you": true, "leader": true},
			{"name": "Ari", "where": "Tern 117, cockpit", "doing": "In the right seat", "online": true, "talking": true},
			{"name": "Juno", "where": "Vantry, port street", "doing": "On foot", "online": true},
			{"name": "Moss", "where": "Last seen at Hale", "doing": "", "online": false}],
		"jobs": [first_job()], "offers": offers(),
		"places": {
			"oru": {"trip_min": 22, "fuel": 0.11, "weather": "Clear, light wind", "law": "City guard, strict", "crew": ["Moss", "Juno"], "note": "Dust storm in the southern basin", "note_tone": "attention"},
			"sill": {"trip_min": 31, "fuel": 0.17, "weather": "Ice storm now", "weather_tone": "attention", "law": "Camp wardens"},
			"hale": {"trip_min": 27, "fuel": 0.14, "weather": "Clear", "law": "Prison guard, strict"},
			"corrin": {"trip_min": 0, "fuel": 0.0, "weather": "Indoors", "law": "Station guard"}},
		"raiders": [["harrow", "grindstone"]],
	})
	match scene:
		"foot":
			s.take({
				"objective": {"title": "First delivery", "time": "54:10 left", "steps": [{"text": "Load 4 crates of medicine", "done": false}, {"text": "1 of 4 strapped down", "done": false}]},
				"prompts": [{"action": "use", "text": "Pick up crate"}, {"action": "tool_use", "text": "Tractor beam"}, {"action": "wrist", "text": "Map and jobs"}],
				"markers": [{"name": "Ari", "distance": 9.0, "bearing": 214.0, "tone": ""}, {"name": "Tern 117", "distance": 22.0, "bearing": 228.0, "tone": "best"}]})
		"air":
			s.take({
				"context": "pilot", "heading": 8.0, "place": "Oru",
				"objective": {"title": "First delivery", "time": "Late: 30% less pay. Over in 102:05", "steps": [{"text": "Call Vantry tower", "done": true}, {"text": "Land on pad 14", "done": false}], "hint": "Follow the lights down. The belly screen shows the pad."},
				"prompts": [{"action": "gear", "text": "Landing gear"}, {"action": "lift_engines", "text": "Lift engines"}, {"action": "autoland", "text": "Land for me"}],
				"markers": [{"name": "Pad 14", "distance": 6800.0, "bearing": 357.0, "tone": "best"}],
				"landing": {"station": "Vantry", "pad": 14, "state": "cleared", "distance": 6800.0, "height": 1240.0, "side": -35.0}})
			s.ship.merge({"mode": "Air", "speed": 215.0, "height": 1240.0, "climb": -12.0, "pitch": -4.0, "roll": 6.0,
				"path": Vector2(1.5, -3.0), "wind_speed": 9.0, "wind_from": 310.0, "panels": 0.0, "skin_temp": 480.0, "stall_near": 0.3}, true)
		"space":
			s.take({
				"context": "pilot", "heading": 74.0, "place": "Open space",
				"objective": {"title": "First delivery", "steps": [{"text": "Line up with Oru", "done": false}, {"text": "Open the heat panels", "done": true}]},
				"prompts": [{"action": "flight_mode", "text": "Start the burn"}, {"action": "panels", "text": "Heat panels"}],
				"markers": [{"name": "Oru", "distance": 9.2e7, "bearing": 71.0, "tone": "best"}],
				"burn": {"to": "Oru", "state": "align", "off_line": 3.2, "total_s": 260.0, "left_s": 260.0, "distance": 9.2e7, "fuel": 0.11}, "landing": {}})
			s.ship.merge({"mode": "Work", "speed": 312.0, "height": null, "path": Vector2(4, 1), "panels": 1.0}, true)



## A crossing with the Wick drive, `warmed` of the way through its minute. In the shape of tl-client's pilot.rs.
static func wick(warmed := 0.0, trouble := "") -> Dictionary:
	return {"glass": 92.0 - 28.0 * warmed, "glass_max": 120.0, "rest_s": 0.0, "dark_s": 0.0, "warm_s": 60.0, "trouble": trouble, "to": "Oru",
		"distance": 9.2e7, "cost": 28.0, "warmed": warmed, "off_line": 0.2 if warmed > 0.2 else 14.0, "state": "warming" if warmed > 0.0 else "align"}


static func news() -> Dictionary:
	return {"open": true, "events": [
		{"place": "Vantry", "title": "Cold medicine for Vantry", "about": "Vantry is running out of cold medicine. The shop pays well for it, and the whole town is watching the shelf.",
			"helps": "Sell cold medicine at the port. Everybody's loads count together.", "so_far": "2.5 of 4 tonnes", "share": 0.625, "until": 3000.0, "over": false, "well": false},
		{"place": "Corrin Ring", "title": "Raiders on the way to Corrin Ring", "about": "Ships bound for Corrin Ring have been lost, and the freighter captains want somebody to do something.",
			"helps": "Beat raiders, or drive them off. It counts wherever you find them.", "so_far": "1 of 3 raiders", "share": 0.333, "until": 1100.0, "over": false, "well": false},
		{"place": "The Patience", "title": "Raiders hold the Patience", "about": "Nobody came in time. Raiders took the Patience's hangar and the cutters' food, and whoever flies near her meets them.",
			"helps": "Beat the raiders who lie off the wreck of the Patience, or drive them off. They stay until somebody does.", "so_far": "0 of 2 raiders", "share": 0.0, "until": null, "over": false, "well": false},
		{"place": "Vantry", "title": "Market evening at Vantry", "about": "", "helps": "", "so_far": "4 of 4 tonnes", "share": 1.0, "until": -5400.0, "over": true, "well": true},
		{"place": "Corrin Ring", "title": "The strike at Corrin Ring", "about": "", "helps": "", "so_far": "1 of 12 tonnes", "share": 0.083, "until": -9000.0, "over": true, "well": false}]}


## The same with the flame to tend, `at` right and up in the glass. `grip` under 1 has a damper on the ship.
static func flame(at := Vector2(0.15, 0.1), temper := "Steady", grip := 1.0) -> Dictionary:
	return wick(0.45).merged({"temper": temper, "damped": {"way": [0.8, 0.6], "force": 0.7} if grip < 1.0 else null,
		"damped_by": [{"id": 9, "far": 14200.0}] if grip < 1.0 else [],
		"flame": {"at": [at.x, at.y], "ring": 0.34 if grip < 1.0 else 0.4, "push": [0.1, 0.2], "next": [0.25, 0.1], "grip": grip,
			"inside": at.length() <= 0.34, "in_hand": true, "skill": 0.6}}, true)


## A damper: another ship lighting a Wick `off` degrees from our nose, or held by it with `grip` left to her.
static func damper(off := 34.0, grip := -1.0) -> Dictionary:
	return {"on": grip >= 0.0, "range": 24000.0, "holds": 9 if grip >= 0.0 else null, "far": 14200.0 if grip >= 0.0 else null, "grip": grip if grip >= 0.0 else null,
		"prey": {"id": 9, "far": 14200.0, "off": off, "warmed": 0.3, "reaches": off < 20.0}}


## In the shape that crates/tl-client/src/deals.rs makes. Prices are the opening ones.
static func deals() -> Dictionary:
	var shelf := func(good: String, name: String, stock: int, here: int, there: Variant) -> Dictionary:
		var buy := range(1, 25).map(func(n: int) -> int: return roundi(here * n * (1.0 + n * 0.002)))
		return {"good": good, "kind": good + "_tonne", "name": name, "crate_kg": 1000, "stock": stock, "room": stock * 2, "price": here,
			"buy": buy, "sell": roundi(here * 0.97), "bring": [], "places": [
				{"name": "Corrin Ring", "price": here, "stock": stock, "age": 0, "here": true, "open": true},
				{"name": "Vantry", "price": there, "stock": 150000, "age": 12, "here": false, "open": true},
				{"name": "Sill camp", "price": null, "stock": null, "age": null, "here": false, "open": false}]}
	var own := func(item: String, good: String, name: String, condition: float, aboard: bool) -> Dictionary:
		return {"item": item, "good": good, "kind": good + "_tonne", "name": name, "condition": condition, "aboard": aboard, "worth": 59, "by_hand": false}
	var tea := [own.call("101", "tea_and_coffee", "Tea and coffee, one tonne", 1.0, false), own.call("102", "tea_and_coffee", "Tea and coffee, one tonne", 0.8, false),
		own.call("103", "tea_and_coffee", "Tea and coffee, one tonne", 1.0, true)]
	var shelves := [shelf.call("tea_and_coffee", "Tea and coffee", 720000, 61, 88), shelf.call("cold_medicine", "Cold medicine", 140000, 385, 410),
		shelf.call("hull_plate", "Hull plate", 95000, 262, 240), shelf.call("drinking_water", "Drinking water", 22000, 64, 18), shelf.call("salvaged_circuits", "Salvaged circuits", 0, 470, null)]
	shelves[0]["bring"] = [59, 106, 165]
	shelves[4]["buy"] = []
	var gear := func(item: String, design: String, quality: int, maker: String, parts: Array) -> Dictionary:
		return {"item": item, "design": design, "quality": quality, "maker": maker, "condition": 1.0 if parts else 0.8, "parts": parts, "worth": 1200}
	return {"open": true,
		"shop": {"place": "Corrin Ring", "tax": 0.02, "shelves": shelves, "crates": tea, "cargo": []},
		"stalls": {"place": "Corrin Ring", "stored": [], "listings": [{"id": 5, "name": "Hull plate, one tonne", "condition": 0.9, "price": 230, "seller": "Ari", "mine": false, "good": "hull_plate_tonne", "gear": null},
				{"id": 7, "name": "gun.ostrell_p9", "condition": 1.0, "price": 1400, "seller": "Juno", "mine": false, "good": "gun.ostrell_p9", "gear": gear.call("701", "gun.ostrell_p9", 940, "Juno", ["sight_window"])}],
			"gear": [gear.call("702", "armour.dray.medium.chest", 720, "Ari", [])],
			"orders": [{"id": 6, "good": "tea_and_coffee_tonne", "name": "Tea and coffee, one tonne", "price": 75, "left": 3, "buyer": "Juno", "mine": false, "ends": 0}]},
		"contracts": {"wanted": [{"key": "00ab", "name": "Rook", "bounty": 1500}], "sites": [{"key": "vantry.pad", "name": "Vantry landing pads"}], "open": [
			{"id": 9, "kind": "contract_haul", "count": 4, "title": "Haul crates", "summary": "Carry someone's crates from one place to another.", "about": "", "poster": "Juno", "mine": false, "ends": 0,
				"from": "Corrin Ring freight lift", "to": "Vantry landing pads", "pay": 900, "share": 0.0, "bond": 150, "hours": 24, "goods": [{"name": "Cold medicine, one tonne", "count": 4}]},
			{"id": 10, "kind": "contract_guard", "count": 30, "title": "Bodyguard", "summary": "Keep someone alive for an agreed time.", "about": "", "poster": "Ari", "mine": false, "ends": 0,
				"from": "Corrin Ring freight lift", "to": "Corrin Ring freight lift", "pay": 600, "share": 0.0, "bond": 0, "hours": 2, "goods": []},
			{"id": 11, "kind": "contract_escort", "count": 1, "title": "Escort", "summary": "Stay with someone until they arrive safely.", "about": "", "poster": "Juno", "mine": false, "ends": 0,
				"from": "Corrin Ring freight lift", "to": "Vantry landing pads", "pay": 450, "share": 0.0, "bond": 0, "hours": 2, "goods": []},
			{"id": 12, "kind": "contract_gunner", "count": 20, "title": "Gunner", "summary": "Man a turret on someone's ship.", "about": "", "poster": "Ari", "mine": false, "ends": 0,
				"from": "Corrin Ring freight lift", "to": "Corrin Ring freight lift", "pay": 400, "share": 0.0, "bond": 0, "hours": 2, "goods": []},
			{"id": 13, "kind": "contract_bounty", "count": 1, "title": "Bring in an outlaw", "summary": "Bring in someone who is already wanted.", "about": "Rook", "poster": "Juno", "mine": false, "ends": 0,
				"from": "Corrin Ring freight lift", "to": "Corrin Ring freight lift", "pay": 800, "share": 0.0, "bond": 0, "hours": 24, "goods": []}]}}


static func _cob(more: Dictionary) -> Dictionary:
	return {"model": "cob", "name": "Cob", "maker": "Dray & Sons", "about": "Two seats, a battery and a bed for one crate of up to 80 cm. Goes up the cargo ramp of a Tern, a Relay, a Shoal, a Gannet or a Commons.",
		"length": 3.19, "mass": 520.0, "speed": 61.2, "crates": 1, "seats": 2, "crate_size": 0.8}.merged(more)


static func ships() -> Dictionary:
	var ship := func(model: String, name: String, maker: String, about: String, more: Dictionary) -> Dictionary:
		return {"model": model, "name": name, "maker": maker, "about": about, "length": 14.0, "pull": 2.4, "crates": 2, "seats": 2}.merged(more, true)
	return {"for_sale": [ship.call("stray", "Stray", "Patchwork Union", "A small tug with one bunk. Cheap to run, and slow to turn a profit on cargo.", {"price": 24000, "crates": 1}),
			ship.call("wren", "Wren", "Dray & Sons", "A small Tern with the same habits. Every gust moves her more.", {"price": 46000})],
		"rovers": [_cob({"price": 12000})],
		"my_rovers": [_cob({"rover": "401", "in_store": true, "back": 7200, "fetch": 0, "loaded": false}), _cob({"rover": "402", "in_store": false, "back": 7200, "fetch": 600, "loaded": false})],
		"mine": [ship.call("tern", "Tern", "Dray & Sons", "", {"ship": "301", "in_store": false, "back": null, "crates": 24, "seats": 9, "pull": 2.6, "length": 40.0}),
			ship.call("wren", "Wren", "Dray & Sons", "A small Tern with the same habits. Every gust moves her more.", {"ship": "302", "in_store": true, "back": 27600})]}


## A tl_core ShipNews "Yours" at Corrin, with one ship for each thing that can be said of one.
static func fleet() -> Dictionary:
	var ship := func(id: String, model: String, at: Dictionary, crates: int, call: Variant) -> Dictionary:
		return {"ship": id, "model": model, "at": at, "hull": 0.94, "fuel": 0.62, "crates": crates, "call": call}
	return {"type": "Yours", "port": 5, "told": false, "ships": [
		ship.call("1", "tern", {"type": "Pad", "station": 7}, 2, {"type": "Can", "fee": 720, "seconds": 40, "mend": false, "unload": false}),
		ship.call("2", "wren", {"type": "Near", "body": 2}, 0, {"type": "Can", "fee": 600, "seconds": 60, "mend": true, "unload": false}),
		ship.call("3", "stoat_crew", {"type": "Space", "body": 5}, 0, {"type": "Waiting", "seconds": 21}),
		ship.call("4", "magpie", {"type": "Space", "body": 5}, 0, "Landing"),
		ship.call("5", "arc_44", {"type": "Pad", "station": 5}, 0, {"type": "Not", "value": "Here"}),
		ship.call("6", "drudge", {"type": "Pad", "station": 7}, 9, {"type": "Can", "fee": 80, "seconds": 40, "mend": false, "unload": true}),
	]}


static func works() -> Dictionary:
	var row := func(method: String, name: String, recovery: float, per_tonne: int, base: int) -> Dictionary:
		return {"key": "lampstone:" + method, "method": method, "name": name, "good": "lampstone", "from": "Lampstone", "gives": "Lampglass rods",
			"recovery": recovery, "per_tonne": per_tonne, "crate_kg": 40, "kept": 30,
			"fee": range(1, 10).map(func(n: int) -> int: return per_tonne * n), "kg": range(1, 10).map(func(n: int) -> int: return int(12 * n * recovery)),
			"minutes": range(1, 10).map(func(n: int) -> int: return base + 3 * n)}
	var stone := range(201, 210).map(func(n: int) -> Dictionary:
		return {"item": str(n), "good": "lampstone", "kind": "lampstone_tonne", "name": "Lampstone, one tonne", "condition": 1.0, "aboard": false, "worth": null, "by_hand": false})
	var ore: Dictionary = row.call("rush", "Rush", 0.62, 40, 6)
	ore.merge({"key": "metal_ore:rush", "good": "metal_ore", "from": "Metal ore", "gives": "Hull plate", "crate_kg": 1000, "kept": 0, "fee": [], "kg": [], "minutes": []}, true)
	return {"place": "Vantry", "crates": stone, "melts": [ore, row.call("slow_leach", "Slow leach", 0.92, 166, 90), row.call("steady_melt", "Steady melt", 0.82, 158, 35),
			row.call("cold_crush", "Cold crush", 0.7, 147, 60), row.call("rush", "Rush", 0.62, 180, 6)],
		"batches": [{"id": 31, "method": "Steady melt", "gives": "Lampglass rods", "kg": 88, "more_kg": 3, "wants": true, "left": 12, "takes": 53}, {"id": 32, "method": "Rush", "gives": "Lampglass rods", "kg": 66, "more_kg": 0, "wants": null, "left": 0, "takes": 15}]}


static func swap() -> Dictionary:
	var c: Array = deals()["shop"]["crates"]
	return {"with": 4, "rev": 3, "mine": {"credits": 0, "crates": [c[0]], "agreed": false}, "theirs": {"credits": 75, "crates": [], "agreed": true}, "can_offer": c.slice(0, 2)}


## In the shape that crates/tl-client/src/tales.rs makes.
static func stories() -> Dictionary:
	var tale := func(id: String, title: String, now: String, more: Dictionary) -> Dictionary:
		var t := {"id": id, "title": title, "summary": "Vex Tolliver wants to beat you more than he wants to win. Then his ship comes apart in the middle of a race.",
			"state": now, "starts_with": "Vex Tolliver", "chapter": "Lap times", "objective": "Ask Fitz what it takes to reach the Ring Cup",
			"way": "The race office is by pad 1 at Vantry.", "notes": null, "ending": null, "ask": null}
		t.merge(more, true)
		return t
	return {"open": true, "following": "second_place", "seeking": null, "stories": [
		tale.call("second_place", "Second Place", "on", {"notes": ["His tail plume burns white on one side.", "The seal is cracked and has been painted over."],
			"ask": {"question": "What do you do first?", "options": [{"id": "stop", "text": "Stop, and pull him out of the wreck", "cost": null}, {"id": "pay", "text": "Pay for a tug and fly on", "cost": 1200}]}}),
		tale.call("cold_hands", "Cold Hands", "on", {}),
		tale.call("find_the_marrow", "Find the Marrow", "new", {"starts_with": "Sefa Brandt"}),
		tale.call("dace_orrin", "Dace Orrin, Alive", "ended", {"ending": {"title": "Heard out", "text": "You played the tape in the open hall, and nobody left before it ended."}})]}


## In the shape that crates/tl-client/src/social.rs makes.
static func social() -> Dictionary:
	var person := func(n: int, name: String, online := false) -> Dictionary: return {"who": n, "name": name, "online": online, "body": n + 100 if online else null}
	var mate := func(n: int, name: String, body: Variant, share := 1, lends := false) -> Dictionary: return {"who": n, "name": name, "body": body, "share": share, "lends": lends}
	return {"open": true, "you": 1, "lends": false, "founding_fee": 5000,
		"friends": [person.call(2, "Ari", true), person.call(4, "Moss")], "asking": [person.call(5, "Wren")],
		"played_with": [person.call(3, "Juno")], "blocked": [person.call(9, "Loud Pete")],
		"parties": [{"id": 71, "leader": 1, "follows": false, "members": [mate.call(1, "Sam", 11), mate.call(2, "Ari", 12, 2, true), mate.call(3, "Juno", 13)]}],
		"invites": [{"id": 72, "by": 7, "name": "Teo"}], "link": null, "offers": [],
		"lessons": {"asking": false, "teaches": true, "may_teach": true, "paused": false, "now": null, "waiting": [person.call(6, "Pip")], "mentors": [{"who": 3, "name": "Juno", "stars": null}],
			"students": 6, "stayed": 1, "stars": 4.4, "looks": ["paint_training_stripes", "patch_first_lesson", "patch_still_flying"], "wears": ["patch_first_lesson"]},
		"company": {"id": 81, "name": "Lamp and Line", "tag": "LAMP"},
		"roster": {"company": {"id": 81, "name": "Lamp and Line", "tag": "LAMP"}, "bank": 12400,
			"ranks": [{"name": "Head", "may": UiPeopleScreen.RIGHTS.keys(), "daily": 0}, {"name": "Officer", "may": ["Invite", "Dismiss", "Ranks", "Spend"], "daily": 2000}, {"name": "Member", "may": [], "daily": 0}],
			"members": [{"who": 1, "name": "Sam", "rank": 0, "online": true}, {"who": 2, "name": "Ari", "rank": 1, "online": true}, {"who": 4, "name": "Moss", "rank": 2, "online": false}],
			"ships": [{"ship": "601", "model": "tern", "at": {"type": "Pad", "station": 5}, "hull": 0.9, "fuel": 0.5, "used": true, "user": "Ari"},
				{"ship": "602", "model": "stray", "at": {"type": "Store", "station": 5}, "hull": 1.0, "fuel": 1.0, "used": false, "user": null},
				{"ship": "603", "model": "pick", "at": null, "hull": 1.0, "fuel": 1.0, "used": false, "user": null}],
			"bases": [{"id": 9, "name": "Lamp House", "body": 2, "station": true}, {"id": 10, "name": "Far Shed", "body": 3, "station": false}], "paint": null, "here": true}}


## `social` with a war going on, an offer to answer and two ships.
static func war() -> Dictionary:
	var none := {"credits": 0, "ships": []}
	var us := {"id": 81, "name": "Lamp and Line", "tag": "LAMP"}
	var card := func(id: int, them: String, goal: Variant, phase: Dictionary, yours: Dictionary, theirs: Dictionary) -> Dictionary:
		return {"id": id, "you": us, "them": {"id": id + 10, "name": them, "tag": "THEM"}, "part": "Member", "speaks": true, "may_risk": true,
			"terms": {"goal": goal, "hours": 48, "allies": 2, "yours": yours, "theirs": theirs}, "ships": [{"ship": "501", "model": "wren"}],
			"phase": phase, "score": [0, 0], "holder": null, "others": [[], []], "asked": []}
	var fort := {"type": "HoldPlace", "site": "ostrell_canyon_fort"}
	var on: Dictionary = card.call(301, "Night Freight", fort, {"type": "On", "ends_in": 93600}, {"credits": 4000, "ships": []}, {"credits": 2500, "ships": ["501"]})
	on.merge({"score": [34, 21], "holder": {"yours": true, "seconds": 20},
		"others": [[{"who": 31, "name": "Juno", "left": null}], [{"who": 32, "name": "Rook", "left": 50400}]]}, true)
	return social().merged({"rivals": [{"id": 91, "name": "Low Orbit Salvage", "tag": "SALV"}, {"id": 92, "name": "Quiet Hands", "tag": "QH"}],
		"war": {"wars": [on, card.call(302, "Ember Trading", "SinkCargo", {"type": "Offered", "yours": true, "lapses_in": 200000}, none, {"credits": 1000, "ships": []})],
			"sites": [{"key": "burrow_old_four", "name": "Old Four"}, {"key": "ostrell_canyon_fort", "name": "Rimwatch"}],
			"limits": {"notice_minutes": 30, "shortest_hours": 2, "longest_hours": 336, "most_allies": 50, "quitter_hours": 24},
			"may": true, "stakes": true, "may_take": true, "hold": [{"ship": "502", "model": "stray"}], "own": [{"ship": "503", "model": "pick"}]}})


static func tern() -> Dictionary:
	return {
		"name": "Tern 117", "model": "tern", "mode": "Work", "speed": 0.0, "height": 0.0, "climb": 0.0,
		"pitch": 0.0, "roll": 0.0, "path": Vector2.ZERO, "throttle": 0.6, "lift": 0.0, "lift_engines": false,
		"hull": 1.0, "shield": 0.86, "fuel": 0.71, "fuel_kg": 14200.0, "reserve_kg": 900.0, "gear": 0.0, "panels": 0.0,
		"skin_temp": 310.0, "heat": 0.34, "stalling": false, "stall_near": 0.0, "g": 1.0, "engines": [0.6, 0.6, 0.6, 0.6],
		"assists": {"hold_velocity": true, "limit_g": true, "prevent_stall": true, "autoland": false}, "docked": "",
		"cargo": {"crates": 4, "room": 24, "kg": 1200.0, "balance": 0.05}, "power": {"used": 17, "total": 24},
		"parts": [
			{"name": "Reactor", "state": 1.0}, {"name": "Cooler", "state": 0.94}, {"name": "Shield", "state": 1.0},
			{"name": "Long drive", "state": 1.0}, {"name": "Air plant", "state": 1.0}, {"name": "Scanner", "state": 1.0},
			{"name": "Engines", "state": 0.88}, {"name": "Left flap", "state": 0.55, "note": "Stiff"}],
	}


## What a new player can start as.
static func begin() -> Array:
	var out := []
	for r: Array in [
		["courier", "Courier", "You carry small loads between the ports. Quick and careful flying pays.", "Wren", "Dray & Sons", 14.0, 2, 2,
			"A short, nimble hauler with room for two crates.", "Medicine for Vantry", "Take the clinic's order down to Vantry before it is needed.", 2400],
		["miner", "Miner", "You cut ore from loose rock and bring it home. The work is slow and steady.", "Pick", "Harrow", 12.5, 3, 1,
			"A stubby workboat with a cutting arm under the nose.", "First load of ore", "Cut a small load from the rocks near Corrin Ring and sell it.", 2100],
		["repairer", "Repairer", "You mend ships and station plating where they break. Someone is always waiting.", "Stray", "Patchwork Union", 11.0, 2, 2,
			"A patched tug with a welding rig and a wide hatch.", "Leak on the outer ring", "Fly round the ring and seal a split panel before more air is lost.", 1900],
		["surveyor", "Surveyor", "You fly out, scan what is there and sell what you learn. Much of it is quiet.", "Fry", "Reefwright", 10.0, 1, 2,
			"A light scout with a long scanner boom.", "Read the beacons", "Scan three old beacons and bring the readings back.", 2000],
		["racer", "Racer", "You fly marked courses against other pilots. The prize goes to the fastest.", "Arc 44", "Halloran Volt", 9.0, 0, 1,
			"A narrow racer that is all engine and very little else.", "Ring trial", "Fly the marked course round Corrin Ring inside the time set.", 2600],
		["pilot", "Pilot for hire", "You take people where they want to go. A smooth landing earns a good tip.", "Linnet", "Calloway & Finch", 15.0, 1, 4,
			"A small shuttle with soft seats and a wide door.", "Two passengers to Vantry", "Carry a teacher and a nurse down to Vantry without a hard knock.", 2300],
		["hunter", "Bounty hunter", "You bring in people the law is looking for. Some of them shoot back.", "Stoat", "Ostrell Heavy", 13.0, 1, 2,
			"A low fighter with one gun and a holding cell.", "A runaway debtor", "Find a debtor hiding near Sill and bring them back unharmed.", 3100]]:
		var e := {}
		var keys := ["key", "title", "about", "ship", "maker", "length", "places", "seats", "ship_about", "job", "job_about", "pay"]
		for i in keys.size():
			e[keys[i]] = r[i]
		out.append(e)
	return out


static func first_job() -> Dictionary:
	return {"id": 1, "title": "First delivery", "line": "4 crates, no hurry", "pay": 1200, "progress": 0.25, "stage": "Load the crates", "now": "Load the crates",
		"steps": [{"text": "Load 4 crates", "done": false}, {"text": "Fly to Vantry", "done": false}, {"text": "Carry them to the clinic", "done": false}], "to": "oru"}


static func offers() -> Array:
	var rows := [
		[10, "Core ice for the Ice Bar", "Mining, Sill to Vantry, bring 20 tonnes", "Cut and fix", 5900, "Low"],
		[11, "Cold cargo to Vantry", "Hauling, 12 crates, spoils in 38 min", "Carry things", 6200, "Medium"],
		[12, "Strip the Patience", "Salvage, first cutter there takes the best", "Cut and fix", 14000, "Medium"],
		[13, "Walk the Slow Lorry home", "Escort, 3 ships wanted, 2 have joined", "Ship guns", 11500, "High"],
		[14, "Find the Marrow survey ship", "Investigation, three clues, no deadline", "Scan and hide", 9800, "Medium"],
		[15, "Four miners to Hale", "Passengers, tips for a calm ride", "Look after people", 3400, "Low"],
		[16, "Bring in Dace Orrin", "Bounty, wanted alive, last seen near Sill", "Fight on foot", 17250, "High"]]
	var out := []
	for r in rows:
		out.append({"id": r[0], "title": r[1], "line": r[2], "group": r[3], "pay": r[4], "danger": r[5],
			"can_take": r[5] != "High", "why_not": "They trust you 1 of 5, and need 3." if r[5] == "High" else "",
			"by_player": r[0] == 13, "off_record": false,
			"about": "", "route": [], "terms": []})
	out[1].merge({
		"about": "Medicine for the port clinic. Keep the crates below 4°C and don't drop them.",
		"route": [{"name": "Corrin Ring", "note": "Bay 6"}, {"name": "Raiders seen", "note": "2 today", "tone": "danger"}, {"name": "Pad 14, Vantry", "note": "22 min away"}],
		"terms": [["Posted by", "Port Clinic, Vantry"], ["Room needed", "12 crates, 20 free"], ["They trust you", "2 of 5, needs 2"],
			["Pay if all arrive", "6,200"], ["Each broken crate", "Lose 700"], ["If you drop the job", "Lose 1 trust"], ["Share with crew", "Up to 4, split evenly"]],
		"warnings": ["If you leave the clinic's launch behind, you lose a fifth of the pay each time."]}, true)
	return out


# The ship's bays, and a dock that sells parts for them

const KINDS := {"Reactor": ["Reactor", 60.0], "Cooler": ["Cooler", 40.0], "Shield": ["Shield", 45.0], "LongDrive": ["Long drive", 55.0], "AirPlant": ["Air plant", 30.0],
	"Scanner": ["Scanner", 18.0], "Engines": ["Engines", 90.0], "Tanks": ["Tanks", 50.0]}
## Maker: how people say it, what it is like, then output, toughness, heat, noise, weight and price, where 1 is the usual.
const MAKERS := {"Harrow": ["Harrow", "Heavy, and lasts", 0.97, 1.35, 0.95, 1.15, 1.45, 1.0], "Ostrell": ["Ostrell", "Takes a beating", 1.0, 1.5, 1.05, 1.2, 1.2, 1.35],
	"Reefwright": ["Reefwright", "Hard to see on a scanner", 0.98, 0.9, 0.9, 0.6, 0.9, 1.4], "Dray": ["Dray & Sons", "Plain and honest", 1.0, 1.0, 1.0, 1.0, 1.0, 1.0],
	"Calloway": ["Calloway & Finch", "Fine work, cool and dear", 1.06, 0.9, 0.95, 0.85, 0.95, 1.8], "Halloran": ["Halloran Volt", "Strong and light, runs hot", 1.15, 0.8, 1.25, 1.1, 0.75, 1.5],
	"Patchwork": ["Patchwork", "Cheap, and feels it", 1.0, 0.85, 1.1, 1.05, 1.05, 0.55]}
const GRADES := {"A": [1.12, 3.0], "B": [1.06, 1.8], "C": [1.0, 1.0], "D": [0.92, 0.6]}
const PLACES := {"Reactor": Vector3(-0.57, -0.65, 5.8), "Cooler": Vector3(1.55, -1.58, 4.6), "Shield": Vector3(1.52, -1.08, 4.6), "LongDrive": Vector3(1.03, -0.27, 5.85),
	"AirPlant": Vector3(1.55, -0.56, 4.62), "Scanner": Vector3(1.19, 2.76, -14.93), "Engines": Vector3(-0.56, -1.57, 5.84), "Tanks": Vector3(-0.49, -1.01, 5.84)}
## Model: maker, kind, shape, weight, price, hits a second and reach of the smallest size.
const SHIP_GUNS := [["Pike Single", "Kettle & Pike", "shell", 140.0, 900, 44.0, 2200.0], ["Gravel", "Harrow", "shell", 190.0, 1100, 80.0, 800.0], ["Mender", "Patchwork Union", "shell", 150.0, 700, 50.0, 1300.0],
	["Torch", "Harrow", "beam", 210.0, 1300, 70.0, 500.0], ["Quill", "Reefwright", "beam", 110.0, 1500, 41.0, 1800.0], ["Hush", "Reefwright", "stunner", 130.0, 1400, 36.0, 1400.0]]


static func part(kind: String, maker := "Dray", grade := "C", size := 2) -> Dictionary:
	var m: Array = MAKERS[maker]
	return {"maker": maker, "by": m[0], "grade": grade, "size": size, "kg": KINDS[kind][1] * pow(3, size - 1) * m[6], "price": roundi(400 * pow(3, size) * m[7] * GRADES[grade][1]),
		"output": m[2] * GRADES[grade][0], "tough": m[3], "heat": m[4], "noise": m[5], "heavy": size > 2, "manner": m[1]}


## What `crates/tl-client/src/engineering.rs` adds to the combat state: a cooler that runs hot, the scanner pulled out and lying
## beside its bay, and a spare somebody paid for.
static func engineering() -> Dictionary:
	var bays := []
	for k: String in KINDS:
		var hot := {"Cooler": ["Hot", "attention"], "Reactor": ["Warm", ""], "Engines": ["Warm", ""]}.get(k, ["Cool", ""]) as Array
		bays.append({"kind": k, "name": KINDS[k][0], "room": "cockpit" if k == "Scanner" else "engine room", "here": k != "Scanner", "at": PLACES[k], "open": k in ["Cooler", "Scanner"], "out": k == "Scanner",
			"fuses": 8, "temp": 40.0, "warm": 0.5, "heat": hot[0], "tone": hot[1], "health": 0.3 if k == "Cooler" else 1.0, "patched": false, "spent": false, "limit": 2, "part": part(k), "power": 1.0, "near": false, "acts": []})
	return {"bays": bays, "carried": null, "heat": 0.78, "focus": null, "trim": {"x": 0.0, "z": 0.3, "most_x": 0.233, "most_z": 0.6}, "supply": 24.0, "shield_strength": 400.0, "fine": false,
		"loose": [{"id": 4, "kind": "Scanner", "name": "Scanner", "at": Vector3(1, 1, -14), "held": null, "mine": false, "health": 0.7, "patched": true, "part": part("Scanner"), "worth": 0},
			{"id": 5, "kind": "Cooler", "name": "Cooler", "at": Vector3(1, -2, 3), "held": null, "mine": false, "health": 1.0, "patched": false, "part": part("Cooler", "Calloway", "B"), "worth": 5832}],
		"first": [{"text": "Put out the fire", "room": "engine room", "far": 0.0, "here": true, "urgent": 74.0}, {"text": "Fit the scanner", "room": "cockpit", "far": 31.0, "here": false, "urgent": 63.0},
			{"text": "Swap a fuse for the cooler", "room": "engine room", "far": 0.0, "here": true, "urgent": 35.0}, {"text": "Seal the hole", "room": "hold", "far": 12.0, "here": false, "urgent": 21.4}]}


## A stand-in for the Game node at a dock. It sells, says how she would fly in about the right proportions, and keeps what it
## was asked for.
class Dock:
	extends RefCounted
	signal replied(seq: int, refusal: String)
	var asked: Array = []
	var mounts := 2

	func ship_order(ask: Dictionary) -> int:
		asked.append(ask)
		return asked.size()

	func refit_offers() -> Dictionary:
		var bays := []
		for k: String in KINDS:
			var rows := []
			for size in [1, 2]:
				for m: String in MAKERS:
					for g: String in GRADES:
						var r := UiDemo.part(k, m, g, size)
						var what := {"type": "Part", "kind": k, "part": {"maker": m, "grade": g, "size": size}, "fit": true}
						r.merge({"power": r["output"] * pow(3, size - 2), "what": what, "spare": what.merged({"fit": false}, true)})
						rows.append(r)
			bays.append({"kind": k, "name": KINDS[k][0], "limit": 2, "at": PLACES[k], "now": null if k == "Scanner" else UiDemo.part(k), "health": 0.3 if k == "Cooler" else 1.0, "patched": false,
				"power": {"Scanner": 0.0, "Cooler": 0.3}.get(k, 1.0), "rows": rows})
		var all := []
		for i in mounts:
			var rows := []
			for n in SHIP_GUNS.size():
				for size in range(1, 2 + i % 3 * 2):
					var what := {"type": "Gun", "mount": i, "gun": [n, size]}
					rows.append(gun(n, size).merged({"price": null if n == 0 and size == 1 else roundi(SHIP_GUNS[n][4] * pow(2.2, size - 1)) - 450, "what": what}, true))
			all.append({"name": "nose gun" if i == 0 else "turret %d" % i, "limit": 1 + i % 3 * 2, "at": Vector3(0, -1.43, -18) if i == 0 else Vector3(0, 3.26, -2 + i), "turret": i > 0, "now": gun(0, 1), "rows": rows,
				"off": {"type": "Gun", "mount": i, "gun": null}, "off_price": -450})
		return {"ship": "Tern", "half": Vector3(11.65, 4.1, 20.0), "bays": bays, "mounts": all}

	static func gun(n: int, size: int) -> Dictionary:
		var g: Array = SHIP_GUNS[n]
		return {"model": g[0], "by": g[1], "size": size, "kg": g[3] * pow(1.8, size - 1), "price": roundi(g[4] * pow(2.2, size - 1)), "kind": g[2], "shape": "Cannon", "each_second": g[5] * pow(1.6, size - 1), "range": g[6], "rounds": 260 if g[2] == "shell" else 0}

	func refit_flies(what: Dictionary) -> Dictionary:
		var out := {"kg": 41200.0, "full": 52600.0, "power": 24.0, "needs": 26, "push": 9.8, "turning": 0.99, "armour": 1.0, "plates": 960.0, "cargo": 9600.0, "shield": 800.0, "charge": 34.0, "cooling": 1.0,
			"scan": 0.0, "guns": 88.0, "words": "The scanner bay is empty.", "drive": true}
		if what.get("type") == "Part":
			var p := UiDemo.part(what["kind"], what["part"]["maker"], what["part"]["grade"], what["part"]["size"])
			var gives: float = p["output"] * pow(3, p["size"] - 2)
			out["kg"] += p["kg"] - (0.0 if what["kind"] == "Scanner" else float(UiDemo.part(what["kind"])["kg"]))
			match what["kind"]:
				"Reactor":
					out["power"] *= gives
					out["cooling"] /= p["heat"]
				"Cooler": out["cooling"] *= gives
				"Shield": out["charge"] *= gives
				"Engines":
					out["push"] *= gives
					out["turning"] *= gives
				"Scanner":
					out["scan"] = 10000.0 * gives
					out["words"] = "She flies as she should."
			if out["cooling"] < 0.85: out["words"] = "She runs hot. Long fights will blow fuses."
		elif what.get("type") == "Gun":
			var g := gun(what["gun"][0], what["gun"][1]) if what["gun"] != null else {"kg": 0.0, "each_second": 0.0}
			out["kg"] += g["kg"] - 140.0
			out["guns"] += g["each_second"] - 44.0
		out["full"] = out["kg"] + 11400.0
		return out
