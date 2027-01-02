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
				{"name": "Corrin Ring", "price": here, "stock": stock, "age": 0, "here": true},
				{"name": "Vantry", "price": there, "stock": 150000, "age": 12, "here": false},
				{"name": "Sill camp", "price": null, "stock": null, "age": null, "here": false}]}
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


static func ships() -> Dictionary:
	var ship := func(model: String, name: String, maker: String, about: String, more: Dictionary) -> Dictionary:
		return {"model": model, "name": name, "maker": maker, "about": about, "length": 14.0, "pull": 2.4, "crates": 2, "seats": 2, "paint": {"colours": ["", "", ""], "rgb": [null, null, null], "wear": 0, "number": null}, "paint_price": 600}.merged(more, true)
	var flies := func(empty: float, full: float, power: int, turn: float, armour: float, drag: float, guns: int, missiles: int) -> Dictionary:
		return {"empty": empty, "full": full, "power": power, "blocks": 24, "turn": turn, "armour": armour, "drag": drag, "guns": guns, "missiles": missiles}
	return {"for_sale": [ship.call("stray", "Stray", "Patchwork Union", "A small tug with one bunk. Cheap to run, and slow to turn a profit on cargo.", {"price": 24000, "crates": 1}),
			ship.call("wren", "Wren", "Dray & Sons", "A small Tern with the same habits. Every gust moves her more.", {"price": 46000})],
		"mine": [ship.call("tern", "Tern", "Dray & Sons", "", {"ship": "301", "in_store": false, "back": null, "cover": "Hull", "wait": 220, "covers": [{"cover": "Parts", "price": 130}, {"cover": "Cargo", "price": 210}], "lost": null, "crates": 24, "seats": 9, "pull": 2.6, "length": 40.0, "fit": "As Dray & Sons build her: 24 crates, one turret and light on her feet.",
				"flies": flies.call(62.0, 110.0, 26, 48.1, 960, 7.5, 2, 0), "fits": [
				ship.call("tern_cargo", "Cargo Tern", "Dray & Sons", "", {"price": 39500, "crates": 40, "seats": 9, "length": 40.0, "flies": flies.call(68.3, 136.3, 26, 43.5, 960, 10.4, 2, 0), "fit": "Four side pods, a roof tank and a crane. She carries the most and needs the longest runway."}),
				ship.call("tern_medical", "Medical Tern", "Dray & Sons", "", {"price": 43500, "crates": 18, "seats": 9, "length": 40.0, "flies": flies.call(65.9, 107.9, 24, 45.8, 960, 9.2, 0, 0), "fit": "A sick bay in a pod with a ramp for stretchers, and floodlights. She has no guns at all."}),
				ship.call("tern_escort", "Escort Tern", "Dray & Sons", "", {"price": 61500, "crates": 8, "seats": 9, "length": 40.0, "flies": flies.call(69.4, 101.4, 28, 41.4, 1536, 11.0, 3, 4), "fit": "Two turrets, four missiles and thick plates. The turrets need a second person in the right seat. She turns slowly and carries eight crates."})]}),
			ship.call("wren", "Wren", "Dray & Sons", "A small Tern with the same habits. Every gust moves her more.", {"ship": "302", "in_store": true, "back": 27600, "cover": "Parts", "wait": 116, "covers": [{"cover": "Cargo", "price": 54}], "lost": null})],
		"colours": [{"key": "sand", "name": "Sand", "rgb": [196, 168, 120], "open": true, "how": ""}, {"key": "brick", "name": "Brick", "rgb": [158, 70, 46], "open": true, "how": ""},
			{"key": "slate", "name": "Slate", "rgb": [92, 104, 116], "open": true, "how": ""}, {"key": "signal_orange", "name": "Signal orange", "rgb": [222, 98, 26], "open": false, "how": "Yours after 3 jobs."}]}


## A tl_core ShipNews "Yours" at Corrin, with one ship for each thing that can be said of one.
static func fleet() -> Dictionary:
	var ship := func(id: String, model: String, at: Dictionary, crates: int, call: Variant) -> Dictionary:
		return {"ship": id, "model": model, "at": at, "hull": 0.94, "fuel": 0.62, "crates": crates, "cover": "Hull", "wait": 220, "call": call}
	return {"type": "Yours", "port": 5, "told": false, "ships": [
		ship.call("1", "tern", {"type": "Pad", "station": 7}, 2, {"type": "Can", "fee": 720, "seconds": 40, "mend": false, "unload": false}),
		ship.call("2", "wren", {"type": "Near", "body": 2}, 0, {"type": "Can", "fee": 600, "seconds": 60, "mend": true, "unload": false}),
		ship.call("3", "stoat_crew", {"type": "Space", "body": 5}, 0, {"type": "Waiting", "seconds": 21}),
		ship.call("4", "magpie", {"type": "Space", "body": 5}, 0, "Landing"),
		ship.call("5", "arc_44", {"type": "Pad", "station": 5}, 0, {"type": "Not", "value": "Here"}),
		ship.call("6", "drudge", {"type": "Pad", "station": 7}, 9, {"type": "Can", "fee": 80, "seconds": 40, "mend": false, "unload": true}),
	]}


## The same with one that was destroyed, which the server puts first. `more` goes over its tl_core Claim.
static func lost(more := {}) -> Dictionary:
	var f := fleet()
	var claim := {"type": "Lost", "cover": "Hull", "seconds": 184, "fee": 0, "whole": 400, "fit": true, "shells": true, "crates": 6}.merged(more, true)
	f["ships"].push_front({"ship": "9", "model": "tern_escort", "at": {"type": "Store", "station": 5}, "hull": 1.0, "fuel": 1.0, "crates": 6, "cover": claim["cover"], "wait": 220, "call": claim})
	return f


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
			"members": [{"who": 1, "name": "Sam", "rank": 0, "online": true}, {"who": 2, "name": "Ari", "rank": 1, "online": true}, {"who": 4, "name": "Moss", "rank": 2, "online": false}]}}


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
