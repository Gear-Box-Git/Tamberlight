extends SceneTree
## godot --headless --path client -s res://audio/tests/music_test.gd
## Every moment in MusicCues that has music, and those beside them that have none. Flies pretend trips, then sits in a
## real Tern model for what AudioDirector tells it. Quits with 1 on failure.

const Aid := preload("res://audio/tests/cabin_test.gd")
const STEP := 0.2
const SHORTS := ["corrin", "oru", "sill", "hale", "ondra", "grindstone"]
const BODIES := {"ondra": 1, "sill": 3, "hale": 4, "grindstone": 58, "patience": 65}

var bad := 0
var checks := 0
var c: MusicCues


func ok(good: bool, what: String) -> void:
	checks += 1
	if not good:
		bad += 1
		printerr("FAIL ", what)


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var errors := Aid.Errors.new()
	OS.add_logger(errors)
	_bank()
	_map()
	_places()
	_jumps()
	_makers()
	_both()
	_gaps()
	_endings()
	_list()
	_aboard()
	SoundBank._shared = null
	ok(errors.seen.is_empty(), "no errors: " + "\n".join(errors.seen))
	print("OK %d checks" % checks if bad == 0 else "%d of %d checks failed" % [bad, checks])
	await Ears.let_go(self)
	quit(1 if bad > 0 else 0)


## All that there is to play is there, plays once, and has a moment.
func _bank() -> void:
	var b := SoundBank.shared()
	var wanted: Array[String] = ["music/corrin"]
	for name in MusicCues.PLACES:
		wanted.append(MusicCues.PLACES[name]["music"])
	for name: String in SHORTS:
		wanted.append("music/%s_short" % name)
	for maker: String in ShipSound.MAKERS.values():
		wanted.append("music/maker_" + maker)
	for id in wanted:
		ok(b.has(id), id + " is there")
		if b.has(id):
			ok(not b.items[id]["loop"], id + " is not marked as a loop")
			ok(not (b.stream(id) as AudioStreamOggVorbis).loop, id + " does not loop")
			ok(b.stream(id).get_length() <= MusicCues.ANY_GAP, id + " is over before the next may start")
	for id in b.items:
		if id.begins_with("music/"):
			ok(id in wanted, id + " has a moment")
	for id: String in MusicCues.SHORT.values():
		ok(id == "" or id in wanted, "%s is an ending" % id)


## The places are where data/world has them.
func _map() -> void:
	var data := ProjectSettings.globalize_path("res://") + "../data/world/"
	var text := FileAccess.get_file_as_string(data + "system.ron") + FileAccess.get_file_as_string(data + "sites.ron")
	var ondra := Vector3.ZERO
	var found: Dictionary[int, Vector3] = {}
	for m in RegEx.create_from_string("\\(id: (\\d+), name: [^\\n]*\\n\\s*place: (Fixed|Facing|Near)\\((?:body: 1, )?pos: \\(([^)]*)\\)").search_all(text):
		var p := m.get_string(3).split_floats(", ")
		var at := Vector3(p[0], p[1], p[2])
		if int(m.get_string(1)) == 1:
			ondra = at
		found[int(m.get_string(1))] = at + (ondra if m.get_string(2) == "Near" else Vector3.ZERO)
	var ours: Dictionary[int, Array] = {5: MusicCues.RING_STAR}
	ours.merge(MusicCues.STILL)
	for name: String in BODIES:
		ours[BODIES[name]] = MusicCues.PLACES[name]["star"]
	for id in ours:
		ok(found.has(id) and found[id].distance_to(Vector3(ours[id][0], ours[id][1], ours[id][2])) < 100.0, "body %d is where the world has it" % id)
	var up := Vector3(cos(deg_to_rad(13.0)), sin(deg_to_rad(13.0)), 0.0) * 199810.0
	var town: Array = MusicCues.PLACES["vantry"]["middle"]
	ok("lat: 13.0, lon: 0.0, elevation: -190.0" in text and up.distance_to(Vector3(town[0], town[1], town[2])) < 5.0, "and so is Vantry")
	ok("name: \"False Bottom\"" in text and "(id: 58, name: \"False Bottom\"" in text and "(id: 65, name: \"Wreck of the Patience\"" in text and "(id: 57, name: \"Odd Lot\"" in text, "stations have the numbers used here")


func pose(frame: int, pos: Array) -> Dictionary:
	return {"frame": {"type": "Body", "value": frame} if frame >= 0 else {"type": "System"}, "pos": pos}


## Flies in a straight line in one frame and gives all that plays on the way.
func fly(frame: int, from: Array, to: Array, speed := 1000.0, maker := "", down := false) -> Array:
	var out: Array = []
	var far := MusicCues._gap(from, to)
	var steps := maxi(ceili(far / speed / STEP), 1)
	for i in steps + 1:
		var k := float(i) / steps
		var id := c.moved(STEP, pose(frame, [lerpf(from[0], to[0], k), lerpf(from[1], to[1], k), lerpf(from[2], to[2], k)]), maker, down)
		if id != "":
			out.append(id)
	return out


func wait(seconds: float) -> void:
	c.moved(seconds, {})


## From so far off, on a long burn and then in the place's own frame, as the game does it.
func arrive(name: String, from: float, turn: float, to: float) -> Array:
	var at: Array = MusicCues.PLACES[name]["star"]
	var out := fly(-1, [at[0] + from, at[1], at[2]], [at[0] + turn, at[1], at[2]])
	out.append_array(fly(BODIES[name], [0.0, 0.0, turn], [0.0, 0.0, to]))
	return out


func _places() -> void:
	# Where each frame begins is in crates/tl-sim/src/frames.rs: 5 km over the air, or 2 km off a station.
	for row: Array in [["sill", 230000.0, 200000.0, 130000.0], ["hale", 190000.0, 160000.0, 92000.0], ["ondra", 2600000.0, 2504000.0, 2150000.0],
			["grindstone", 30000.0, 2100.0, 300.0], ["patience", 9000.0, 2170.0, 400.0]]:
		c = MusicCues.new()
		ok(arrive(row[0], row[1], row[2], row[3]) == ["music/" + row[0]], "%s has its theme once on the way there" % row[0])
		wait(2000)
		ok(fly(BODIES[row[0]], [0, 0, row[3]], [0, 0, row[2]]).is_empty() and arrive(row[0], row[1], row[2], row[3]).is_empty(), "going up and coming back to %s is no new arrival" % row[0])
	c = MusicCues.new()
	var at: Array = MusicCues.PLACES["sill"]["star"]
	ok(fly(-1, [at[0] - 900000.0, at[1] + 300000.0, at[2]], [at[0] + 900000.0, at[1] + 300000.0, at[2]], 2500.0).is_empty(), "passing Sill by is no arrival")
	# Vantry in Oru's frame, which is the one ships are in there.
	c = MusicCues.new()
	var town: Array = MusicCues.PLACES["vantry"]["middle"]
	var over := [town[0] * 1.3, town[1] * 1.3, 0.0]
	ok(fly(MusicCues.ORU, over, town) == ["music/oru"], "Vantry has its theme on the way down")
	ok(c.cleared(7) == "", "and not again when the tower answers")
	c = MusicCues.new()
	ok(fly(MusicCues.ORU, over, [town[0] * 1.1, town[1] * 1.1, 0.0]).is_empty() and c.cleared(7) == "music/oru", "or earlier, when the tower answers")
	# From Odd Lot, right beside her, one comes straight from that station's frame.
	c = MusicCues.new()
	wait(200)
	ok(fly(57, [0.0, 0.0, 0.0], [600.0, 50.0, -550.0], 50.0) == ["music/patience"], "the Patience has her theme from Odd Lot as well")


## What the game moves has not flown.
func _jumps() -> void:
	c = MusicCues.new()
	fly(5, [0, 0, 100], [0, 0, 110])
	for to: Array in [[3, [0, 0, 129000]], [4, [0, 0, 94000]], [1, [0, 0, 2150000]], [58, [0, 0, 300]], [65, [0, 0, 20]], [7, [0, 0, 3000]], [2, [194688, 47000, 0]]]:
		ok(fly(to[0], to[1], to[1]).is_empty(), "put down in frame %d, nothing plays" % to[0])
		wait(300)
	c = MusicCues.new()
	fly(5, [0, 0, 100], [0, 0, 110])
	ok(c.moved(STEP, pose(5, [0, 0, 3000])) == "", "put outside the Ring, nothing plays")
	c = MusicCues.new()
	fly(3, [0, 0, 126000], [0, 0, 126000], 1000.0, "dray", true)
	for i in 30:
		c.moved(STEP, pose(3, [0, 0, 126000]), "dray", true)
	ok(fly(4, [0, 0, 94000], [0, 0, 96000], 100.0, "dray").is_empty(), "put into the air somewhere else is not taking off")


## Stands, then goes up.
func take_off(maker: String, stood := 5.0, frame := 3, ground := 126000.0) -> Array:
	var out: Array = []
	for i in ceili(stood / STEP):
		out.append(c.moved(STEP, pose(frame, [0, 0, ground]), maker, true))
	out.append_array(fly(frame, [0, 0, ground], [0, 0, ground + 800.0], 50.0, maker))
	return out.filter(func(id: String) -> bool: return id != "")


func _makers() -> void:
	for maker: String in ShipSound.MAKERS.values():
		c = MusicCues.new()
		ok(take_off(maker) == ["music/maker_" + maker], maker + " is heard when her ship takes off")
		wait(3000)
		ok(take_off(maker).is_empty(), maker + " only the first time")
	c = MusicCues.new()
	ok(take_off("").is_empty(), "not as a passenger")
	ok(take_off("dray", 1.0).is_empty(), "not after a bounce")
	ok(fly(3, [0, 0, 127000], [0, 0, 129000], 50.0, "dray").is_empty(), "nor on taking the controls in the air")
	for i in 30:
		c.moved(STEP, pose(3, [0, 0, 126000]), "dray", true)
	ok(fly(3, [0, 0, 126000], [0, 0, 126100], 50.0, "dray").is_empty(), "nor before she is well up")
	fly(3, [0, 0, 126100], [0, 0, 126100], 50.0, "dray", true)
	wait(200)
	ok(take_off("dray") == ["music/maker_dray"], "a hop costs nothing")
	wait(200)
	c.quiet = true
	ok(take_off("volt").is_empty(), "never in a fight")
	c.quiet = false
	wait(200)
	ok(take_off("volt") == ["music/maker_volt"], "but the next time")
	# With a course set she is measured from the star before she has left her dock.
	c = MusicCues.new()
	for i in 30:
		c.moved(STEP, pose(50, [0, 0, 150]), "reef", true)
	var at: Array = [3.92e8, 1.0e6, 9.0e6]
	for i in 30:
		c.moved(STEP, pose(-1, at), "reef", true)
	ok(fly(-1, at, [at[0], at[1], at[2] + 900.0], 50.0, "reef") == ["music/maker_reef"], "a course set at the dock changes nothing")


func leave_ring(maker: String) -> Array:
	for i in 30:
		c.moved(STEP, pose(5, [0, 0, 250]), maker, true)
	return fly(5, [0, 0, 250], [0, 0, 1500], 60.0, maker)


## A place and a maker at the same moment.
func _both() -> void:
	c = MusicCues.new()
	ok(leave_ring("harrow") == ["music/corrin"], "leaving Corrin Ring, the place wins and nothing waits")
	wait(200)
	ok(take_off("harrow") == ["music/maker_harrow"], "the maker is heard the next time")
	wait(200)
	ok(leave_ring("finch") == ["music/maker_finch"], "once the Ring has had its theme, a new ship has hers there")
	wait(200)
	ok(leave_ring("finch").is_empty(), "and then there is nothing left to play")
	c = MusicCues.new()
	fly(5, [0, 0, 100], [0, 0, 250], 60.0)
	var ring := MusicCues.RING_STAR
	fly(-1, [ring[0], ring[1], ring[2] + 250.0], [ring[0], ring[1], ring[2] + 250.0])
	ok(fly(-1, [ring[0], ring[1], ring[2] + 250.0], [ring[0], ring[1], ring[2] + 1500.0], 60.0) == ["music/corrin"], "the Ring has its theme with a course set in the hangar too")


func _gaps() -> void:
	c = MusicCues.new()
	var when: Dictionary[String, float] = {}
	var heard := [-INF, 0]
	var note := func(id: String) -> void:
		if id == "":
			return
		ok(c._clock - heard[0] >= MusicCues.ANY_GAP, "%s keeps its distance" % id)
		ok(c._clock - when.get(id, -INF) >= MusicCues.SAME_GAP, "%s does not come back too soon" % id)
		heard[0] = c._clock
		heard[1] += 1
		when[id] = c._clock
	# Two hours of hopping from place to place as fast as can be, finishing a job and taking off at each.
	for i in 3000:
		var spot: Array = [["sill", 201000.0], ["hale", 161000.0], ["grindstone", 12000.0], ["patience", 1500.0]][i % 4]
		c.here = spot[0]
		wait(2.0)
		note.call(c.moved(STEP, pose(BODIES[spot[0]], [0, 0, spot[1] + 200.0]), "dray"))
		note.call(c.moved(STEP, pose(BODIES[spot[0]], [0, 0, spot[1] - 200.0]), "dray"))
		note.call(c.paid())
	ok(heard[1] > 5 and heard[1] < 60, "music stays rare: %d in %.0f min" % [heard[1], c._clock / 60.0])


func _endings() -> void:
	for row: Array in [["oru", "oru"], ["sill", "sill"], ["hale", "hale"], ["ondra", "ondra"], ["grindstone", "grindstone"], ["corrin", "corrin"], ["harrow", "corrin"], ["", "corrin"]]:
		c = MusicCues.new()
		c.here = row[0]
		ok(c.paid() == "music/%s_short" % row[1], "paid at '%s'" % row[0])
		wait(50)
		ok(c.paid() == "", "not twice running")
	c = MusicCues.new()
	c.here = "patience"
	ok(c.paid() == "", "nothing cheers on the Patience")
	c.here = "sill"
	c.quiet = true
	ok(c.paid() == "", "nor in a fight")


## Every cue stands in both lists.
func _list() -> void:
	var code := FileAccess.get_file_as_string("res://audio/music_cues.gd").get_slice("class_name MusicCues", 1).get_slice("const ", 0)
	var guide := FileAccess.get_file_as_string("res://audio/README.md")
	for id in SoundBank.shared().items:
		if id.begins_with("music/"):
			var said := "music/maker_*" if id.begins_with("music/maker_") else "the short ending" if id.ends_with("_short") else id
			ok(said in code and said in guide, "%s is in the lists of moments" % id)


## What the director makes of the game: who made the ship, whether she stands, what forbids music, and that it plays.
func _aboard() -> void:
	var game := Aid.FakeGame.new()
	var boot := Aid.Boot.new()
	var d := AudioDirector.new()
	root.add_child(game)
	root.add_child(boot)
	boot.add_child(boot.entities)
	boot.add_child(d)
	var ship := ShipModel.create("stoat")
	ship.set_process(false)
	boot.entities.add_child(ship)
	boot.entities.ships[10] = ship
	d.set_process(false)
	d.listen_to(game)
	game.spawned.emit(10, {"kind": {"type": "Ship", "model": "stoat"}})
	var tell := func(height: float, seconds: float, landing: String, more := {}) -> String:
		game.me = {"id": 1, "context": "pilot", "here": "sill", "air_density": 0.0, "person": {"helmet_on": false}, "combat": {}, "own_ship": {"fuel": 1.0, "heat": 0.0, "stalling": false}, "pilot": {}, "landing": {"state": landing}}
		game.me.merge(more, true)
		var flown := {"mode": "Work", "throttle": 0.0, "lift": 0.0, "gear": 0.0, "panels": 0.0, "flaps": [0.0, 0.0], "skin_temp": 280.0, "dimmed": more.get("dimmed", 0.0)}
		d._music.stop()
		for i in ceili(seconds / STEP):
			game.state_changed.emit(10, {"ship": flown, "air_density": 0.0, "speed": 0.0, "pose": pose(3, [0, 0, height])})
			d._process(STEP)
			if d._music.playing:
				return d._music.stream.resource_path.get_file()
		return ""
	tell.call(126000.0, 5.0, "down")
	var raider := {"raider": true, "status": "Working", "far": 4000.0}
	ok(tell.call(126100.0, 8.0, "", {"combat": {"contacts": [raider], "incoming": []}}) == "", "a raider near keeps the music away")
	tell.call(126000.0, 5.0, "down")
	ok(tell.call(126100.0, 8.0, "", {"combat": {"contacts": [], "incoming": [{}]}}) == "", "so does a missile")
	tell.call(126000.0, 5.0, "down")
	ok(tell.call(126100.0, 8.0, "", {"dimmed": 0.3}) == "", "and a Wick drive at work")
	tell.call(126000.0, 5.0, "down")
	ok(tell.call(126100.0, 8.0, "", {"own_ship": null}) == "", "and somebody else at the controls")
	tell.call(126000.0, 5.0, "landed")
	raider["status"] = "Disabled"
	ok(tell.call(126100.0, 8.0, "", {"combat": {"contacts": [raider], "incoming": []}}) == "maker_ostrell.ogg", "a beaten raider does not")
	d._music.stop()
	d.cues._clock += 200.0
	game.event.emit({"type": "JobChanged", "job": 1, "stage": 1, "done": true})
	ok(d._music.playing and d._music.stream.resource_path.ends_with("sill_short.ogg"), "a job paid on Sill has Sill's ending")
	var playing := d._music.stream
	d.play_music("music/corrin")
	ok(d._music.stream == playing, "and nothing cuts it off")
	boot.free()
	game.free()
