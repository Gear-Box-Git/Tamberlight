extends SceneTree
## godot --headless --path client -s res://audio/tests/fight_test.gd
## Tells the fight sounds what a server would say and checks what is heard. Quits with 1 on failure.

const DT := 1.0 / 60.0
const KIT := {"guns": [], "in_hand": null, "worn": [], "paint": {"colours": [null, null, null], "number": null}, "blade": null, "thrown": [], "dressings": 0, "supplies": 0}
const GUN := {"id": "dray_courier", "parts": [], "loaded": 12, "spare": 24}


class Errors:
	extends Logger
	var seen: Array[String] = []
	func _log_error(_f: String, file: String, line: int, code: String, why: String, _n: bool, _type: int, _t: Array[ScriptBacktrace]) -> void:
		seen.append("%s:%d %s %s" % [file, line, code, why])


class FakeGame:
	extends Node
	var ships := {}
	var at := {}
	func ship_of(id: int) -> int: return ships.get(id, -1)
	func transform_of(id: int) -> Transform3D: return Transform3D(Basis(), at.get(id, Vector3.ZERO))


class FakeStage:
	extends Node3D
	var people: Dictionary[int, Node3D] = {}
	var ships: Dictionary[int, ShipModel] = {}
	var places: Dictionary[int, Place] = {}
	var seams: Dictionary[String, Node3D] = {}


class FakeBoot:
	extends Node3D
	var entities := FakeStage.new()
	var world: World
	func _init() -> void: add_child(entities)


## Writes down what is asked of it instead of playing it.
class Ear:
	extends AudioDirector
	var heard: Array[String] = []
	var loud: Array[float] = []
	func play_at(id: String, _at: Vector3, extra_db := 0.0, _spread := 0.04, _own := false) -> void: _note(id, extra_db)
	func play(id: String, extra_db := 0.0) -> void: _note(id, extra_db)
	func _note(id: String, db: float) -> void:
		heard.append(id)
		loud.append(db)


var bad := 0
var checks := 0
var boot := FakeBoot.new()
var game := FakeGame.new()
var ear := Ear.new()
var part: FightSound
var me := {"id": 1, "context": "foot"}


## Every kind of gun has a sound for all it does, and a pump gun does not load like a pistol.
func _voices() -> void:
	var pistol := {"kind": "Pistol", "energy": "Bullet", "ammo": "Mm9", "feed": "Magazine", "modes": ["Single"]}
	var pump := {"kind": "shotgun", "energy": "bullet", "ammo": "shell12", "feed": "tube", "works": "pump", "modes": 1} # as the counter tells it
	var pocket := {"kind": "Pistol", "energy": "Bullet", "ammo": "Long44", "feed": "Tube", "modes": ["Single"]}
	var twin := {"kind": "Shotgun", "energy": "Bullet", "ammo": "Shell12", "feed": "Break", "modes": ["Single"]}
	var lever := {"kind": "Rifle", "energy": "Bullet", "ammo": "Long44", "feed": "Tube", "modes": ["Lever"]}
	var hunter := {"kind": "LongGun", "energy": "Bullet", "ammo": "Mm102", "feed": "Magazine", "modes": ["Bolt"]}
	var rifle := {"kind": "Rifle", "energy": "Bullet", "ammo": "Mm68", "feed": "Magazine", "modes": ["Single", "Auto"]}
	ok(GunVoice.shot(pump) == "gun/shotgun" and GunVoice.worked(pump) == "gun/pump" and GunVoice.moment("RoundIn", pump) == "gun/shell_in", "a pump gun is pumped and takes shells")
	ok(GunVoice.shot(lever) == "gun/lever_rifle" and GunVoice.worked(lever) == "gun/work_lever" and GunVoice.moment("RoundIn", lever) == "gun/round_in", "a lever is worked")
	ok(GunVoice.worked(hunter) == "gun/turnbolt" and GunVoice.moment("Worked", hunter) == "gun/turnbolt", "a bolt is turned")
	ok(GunVoice.moment("MagazineIn", pistol) == "gun/pistol_in" and GunVoice.moment("Worked", pistol) == "gun/slide", "a pistol has a slide")
	ok(GunVoice.moment("MagazineIn", rifle) == "gun/mag_in" and GunVoice.moment("Worked", rifle) == "gun/bolt" and GunVoice.worked(rifle) == "", "a rifle has a bolt that works itself")
	ok(GunVoice.moment("Closed", twin) == "gun/close" and GunVoice.moment("ReloadDone", twin) == "" and GunVoice.moment("ReloadDone", rifle) == "", "the end of loading makes no noise of its own")
	ok(GunVoice.shot(pocket) == "gun/revolver", "the Pocket Five barks like a revolver")
	var silent := []
	for spec: Dictionary in [pistol, pump, pocket, twin, lever, hunter, rifle]:
		var ids := [GunVoice.shot(spec), GunVoice.worked(spec)]
		for event: String in ["Empty", "TooHot", "LeverMoving", "Jammed", "Cleared", "MagazineOut", "MagazineIn", "Opened", "RoundIn", "Closed", "Worked"]:
			ids.append(GunVoice.moment(event, spec))
		silent.append_array(ids.filter(func(id: String) -> bool: return id != "" and not SoundBank.shared().has(id)))
	for kind: String in GunVoice.SHOTS.values() + ["beam", "rail", "far"]:
		if not SoundBank.shared().has("gun/" + kind):
			silent.append(kind)
	ok(silent.is_empty(), "every gun sound is there: %s" % [silent])


func ok(good: bool, what: String) -> void:
	checks += 1
	if not good:
		bad += 1
		printerr("FAIL %s: %s" % [what, ear.heard])


func _initialize() -> void:
	_run.call_deferred()


func tell(event: Dictionary) -> Array[String]:
	ear.heard.clear()
	ear.loud.clear()
	part.on_event({"type": "Fight", "value": event})
	return ear.heard


func wait(seconds: float) -> Array[String]:
	ear.heard.clear()
	for i in roundi(seconds / DT):
		part.hear(DT, me)
	return ear.heard


func hurt(more := {}) -> Dictionary:
	var out := {"type": "Hurt", "bleeding": [false, false, false, false, false, false], "blood": 1.0, "blur": 0.0, "can_run": true, "left": null}
	return out.merged(more, true)


func kit(more := {}) -> Dictionary:
	return {"type": "Kit"}.merged(KIT).merged(more, true)


func _run() -> void:
	var errors := Errors.new()
	OS.add_logger(errors)
	root.add_child(boot)
	root.add_child(game)
	var eye := Camera3D.new()
	root.add_child(eye)
	eye.make_current()
	boot.add_child(ear)
	ear.set_process(false)
	ear._game = game
	for p in ear.parts:
		if p is FightSound:
			part = p
	boot.entities.people[1] = boot
	boot.entities.people[2] = boot
	for id: String in ["care/wrap", "care/tie", "care/rub", "mine/pick", "mine/pan", "body/heart", "body/ring", "body/wake", "gear/plate", "gear/paint", "gear/pouch", "gear/draw", "gear/sling",
			"law/hail", "law/notice", "felt/shot", "felt/touch", "hit/metal", "hit/dirt", "throw/bounce", "throw/stick", "blast/foam"]:
		ok(SoundBank.shared().has(id), "the bank has " + id)
	ear.air_here = AudioMix.SEA_AIR
	part._place.sky = AudioMix.SEA_AIR
	_voices()
	_joining()
	_hands()
	_wounds()
	_law()
	_reach()
	part.forget()
	wait(4.0)
	ok(is_equal_approx(part._cut, FightSound.OPEN) and not part._breath.player.playing, "all clear after leaving")
	OS.remove_logger(errors)
	for e in errors.seen:
		bad += 1
		printerr("ERROR ", e)
	for n: Node in [boot, game, eye]:
		n.free()
	var around := AudioServer.get_bus_index("Around")
	checks += 1
	if AudioServer.get_bus_effect_count(around) != 1:
		bad += 1
		printerr("FAIL the muffling filter stays behind")
	print("OK %d checks" % checks if bad == 0 else "%d of %d failed" % [bad, checks])
	await Ears.let_go(self)
	quit(1 if bad else 0)


## What the server repeats on joining has not just happened.
func _joining() -> void:
	part.hear(DT, me)
	tell(kit({"guns": [GUN], "worn": [{"id": "dray_medium_chest"}]}))
	for e: Dictionary in [kit(), {"type": "Wanted", "who": 1, "wanted": true}, {"type": "Prison", "left": 60, "block": 0, "dug": [0]},
			{"type": "Holding", "who": 2, "gun": null}, {"type": "Holding", "who": 2, "gun": ["ostrell_p9", []]}, {"type": "Fettle", "who": 1, "how": "Pressing"}, hurt()]:
		ok(tell(e).is_empty(), "joining is silent")
	part.forget()
	wait(2.0)
	ok(tell({"type": "Holding", "who": 2, "gun": ["ostrell_p9", []]}).is_empty(), "who comes into sight armed did not just draw")


func _hands() -> void:
	ok(tell(kit()).is_empty(), "the first kit is not news")
	ok(tell(kit({"guns": [GUN]})) == ["gear/draw"], "a gun taken")
	ok(tell(kit({"guns": [GUN.merged({"loaded": 3}, true)]})).is_empty(), "shots fired are not handling")
	ok(tell(kit({"guns": [GUN.merged({"loaded": 3, "parts": ["scope"]}, true)]})) == ["gun/close"], "a part fitted")
	ok(tell(kit()) == ["gear/sling"], "a gun stored")
	ok(tell(kit({"thrown": [["dray_smoke", 1]]})) == ["gear/pouch"], "something small bought")
	ok(tell(kit({"thrown": [["dray_smoke", 0]]})).is_empty(), "something small thrown")
	ok(tell(kit({"worn": [{"id": "dray_medium_chest"}]})) == ["gear/plate"], "a plate put on")
	ok(tell(kit({"worn": [{"id": "dray_medium_chest"}], "paint": {"colours": [[1, 2, 3], null, null], "number": 7}})) == ["gear/paint"], "paint")
	ok(tell({"type": "Holding", "who": 2, "gun": null}) == ["gear/sling"], "a gun put away")
	ok(tell({"type": "Holding", "who": 2, "gun": ["ostrell_p9", []]}) == ["gear/draw"], "a gun drawn")
	ok(tell({"type": "Gun", "who": 1, "what": "NothingToLoad"}) == ["gear/pouch"], "nothing to load")
	ok(tell({"type": "Gun", "who": 1, "what": {"type": "ReloadStarted", "from_pack": true}}) == ["gear/pouch"], "out of the pack")
	for work: String in FightSound.WORK:
		tell({"type": "Doing", "work": work, "seconds": 5.0})
		var ids: Array = FightSound.WORK[work][0]
		var made := wait(4.0)
		ok(made.size() in range(2, 9) and made.all(func(id: String) -> bool: return id in ids), "hands at work: " + work)
		tell({"type": "Doing", "work": null, "seconds": 0.0})
		ok(wait(3.0).is_empty(), "and done: " + work)
	tell({"type": "Doing", "work": "Digging", "seconds": 40.0})
	ok(not wait(4.0).has("mine/pick"), "crawling is not digging")
	tell({"type": "Doing", "work": null, "seconds": 0.0})


func _wounds() -> void:
	ok(wait(3.0).is_empty(), "nothing is heard of a whole body")
	ok(tell(hurt({"bleeding": [true, false, false, false, false, false], "blood": 0.9})).is_empty(), "a new wound has the sound of its hit only")
	ok(tell(hurt({"blood": 0.9})) == ["care/tie"], "a wound closed")
	tell(hurt({"blood": 0.6}))
	var slow := wait(6.0).count("body/heart")
	tell(hurt({"blood": 0.48}))
	var fast := wait(6.0).count("body/heart")
	ok(slow >= 6 and fast > slow and fast < 14, "the heart races as blood is lost: %d, %d" % [slow, fast])
	tell({"type": "Fettle", "who": 1, "how": "Down"})
	tell(hurt({"blood": 0.4, "left": 100.0}))
	wait(3.0)
	ok(part._cut < 2000.0 and part._cut > 500.0, "the world goes dull when down: %.0f Hz" % part._cut)
	ok(part._breath.player.playing, "and the breath is heard")
	ok(tell({"type": "Fettle", "who": 1, "how": "Pressing"}) == ["care/rub"], "a hand on the wound")
	tell({"type": "Died", "by": null, "wakes_in": 8.0})
	ok(tell(kit()).is_empty(), "the dead do not hear their pack fall")
	ok(wait(3.0).is_empty() and part._cut < 200.0, "then nothing")
	tell({"type": "Fettle", "who": 1, "how": "Up"})
	ok(tell({"type": "Woke", "place": "the clinic"}).has("body/wake"), "a breath on waking")
	ok(tell(hurt()).is_empty() and tell(kit()).is_empty(), "made whole without a sound")
	wait(12.0)
	ok(is_equal_approx(part._cut, FightSound.OPEN), "and the world comes back")
	tell({"type": "Hands", "winded": 1.0})
	wait(1.5)
	ok(part._breath.level > 0.2, "out of breath")
	tell({"type": "Hands", "winded": 0.0})
	ok(tell({"type": "Went", "id": 1, "kind": "ostrell_frag", "place": Vector3(3, 0, 0)}) == ["body/ring"], "ears ring after a blast")
	ok(tell({"type": "Went", "id": 1, "kind": "ostrell_frag", "place": Vector3(30, 0, 0)}).is_empty(), "but not a far one")
	ok(tell({"type": "Went", "id": 1, "kind": "dray_smoke", "place": Vector3(1, 0, 0)}).is_empty(), "or smoke")
	wait(8.0)


func _law() -> void:
	ok(tell({"type": "Stopped", "by": 2}) == ["law/hail"], "a marshal calls")
	ok(tell({"type": "Wanted", "who": 2, "wanted": true}).is_empty(), "others who are wanted")
	ok(tell({"type": "Wanted", "who": 1, "wanted": true}) == ["law/notice"], "wanted")
	ok(tell({"type": "Wanted", "who": 1, "wanted": true}).is_empty(), "told twice")
	ok(tell({"type": "Wanted", "who": 1, "wanted": false}) == ["ui/ok"], "forgiven")
	ok(tell({"type": "Prison", "left": 60, "block": 0, "dug": [0, 0]}) == ["door/ship_close"], "the cell door")
	tell({"type": "Doing", "work": "Digging", "seconds": 6.0})
	tell({"type": "Doing", "work": null, "seconds": 0.0})
	ok(tell({"type": "Prison", "left": 55, "block": 0, "dug": [0, 900]}).is_empty(), "another block's ore")
	ok(tell({"type": "Prison", "left": 50, "block": 0, "dug": [900, 900]}) == ["crate/set"], "ore weighed in")
	ok(tell({"type": "Prison", "left": null, "block": 0, "dug": [900, 900]}) == ["ui/ok"], "free")


## Air, hulls and space between a noise and the player.
func _reach() -> void:
	var say := func(who: int) -> Array[String]:
		ear.heard.clear()
		ear.loud.clear()
		part.heard("gun/rifle", Vector3(5, 0, 0), 0.0, who)
		return ear.heard
	ok(say.call(2) == ["gun/rifle"] and ear.loud[0] == 0.0, "in the open")
	ok(say.call(1) == ["gun/rifle"], "one's own")
	ear.air_here = 0.0
	part._place.sky = 0.0
	ok(say.call(2).is_empty(), "nothing crosses space")
	ok(say.call(1) == ["felt/shot"], "one's own is felt")
	part.heard("gun/mag_in", Vector3.ZERO, 0.0, 1)
	ok(ear.heard[-1] == "felt/touch", "and so is a magazine")
	ear.aboard = 9
	ear.air_here = AudioMix.SEA_AIR
	game.ships = {1: 9, 2: 9}
	ok(say.call(2) == ["gun/rifle"] and ear.loud[0] == 0.0, "in the same ship")
	game.ships = {1: 9}
	ok(say.call(2).is_empty(), "outside a ship in space")
	part._place.sky = AudioMix.SEA_AIR
	part._place.open_ship = false
	ok(say.call(2) == ["gun/rifle"] and ear.loud[0] < -10.0, "outside a shut ship on the ground")
	game.ships = {}
	ear.aboard = -1
