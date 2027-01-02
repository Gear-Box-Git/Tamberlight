class_name FightSound
extends SoundPart
## A fight on foot as the player hears it: hands at work on wounds, guns and gear, the law, and what being hurt
## sounds like from inside. It also knows how a noise at some spot reaches the player, which FightFx asks of it.
## Warnings are notices on the screen, which UiSound gives a sound.

## What busy hands sound like: ids, seconds between two of them, decibels.
const WORK := {
	"Dressing": [["care/wrap"], 0.75, 0.0], "HelpingUp": [["foot/cloth", "foot/grab"], 0.9, -3.0], "PatchingSuit": [["care/rub"], 0.65, 0.0],
	"Digging": [["mine/pick"], 1.15, 0.0], "Mending": [["hangar/tool"], 1.4, -9.0], "Cooking": [["mine/pan"], 1.1, 0.0], "Eating": [["mine/pan"], 2.3, -9.0]}
const CRAWL := [["foot/grab", "foot/cloth"], 0.7, -3.0]
## Digging that takes longer than this many seconds is the crawl through the vent.
const LONG := 30.0
## What the server says in the first moments after joining was so before.
const SETTLE := 1.0
## Air too thin to carry a gun to the ear of whoever fires it.
const THIN := 0.05
## In this many metres of a blast the ears ring.
const DEAFENED := 9.0
const OPEN := 18000.0
## The player's own noises are at the ear, and this much louder than one radius away, decibels. They are not placed:
## that near, a placed sound is as loud as Godot lets it be, whatever its gain.
const OWN := 4.0
const HELPLESS := ["Down", "Pressing", "Still"]

static var current: FightSound

var _me := -1
var _age := 0.0
var _place: PlaceSound
var _feet: PersonSound
var _work := []
var _work_for := ""
var _left := 0.0
var _step := 0.0
var _kit := {}
var _guns: Dictionary[int, String] = {} ## what everyone has in hand
var _look := 0.0
var _hurt := {"bleeding": [], "blood": 1.0, "blur": 0.0, "left": null}
var _winded := 0.0
var _how := "Up"
var _dead := false
var _deaf := 0.0
var _beat := 0.0
var _breath: LoopLayer
var _wanted := false
var _prison := {}
var _muffle := AudioEffectLowPassFilter.new()
var _cut := OPEN


func _enter_tree() -> void:
	current = self
	_muffle.cutoff_hz = OPEN
	AudioServer.add_bus_effect(AudioServer.get_bus_index("Around"), _muffle)


func _exit_tree() -> void:
	if current == self:
		current = null
	var bus := AudioServer.get_bus_index("Around")
	for i in AudioServer.get_bus_effect_count(bus):
		if AudioServer.get_bus_effect(bus, i) == _muffle:
			AudioServer.remove_bus_effect(bus, i)
			return


func _ready() -> void:
	for part in director.parts:
		if part is PlaceSound:
			_place = part
		elif part is PersonSound:
			_feet = part


func forget() -> void:
	_age = 0.0
	_work = []
	_work_for = ""
	_kit = {}
	_guns.clear()
	_hurt = {"bleeding": [], "blood": 1.0, "blur": 0.0, "left": null}
	_winded = 0.0
	_how = "Up"
	_dead = false
	_deaf = 0.0
	_wanted = false
	_prison = {}


# How it reaches the player


## Plays a noise of someone's, or with no `who` of something lying or flying there.
func heard(id: String, at: Vector3, db := 0.0, who := -1) -> void:
	if director.stage == null or not SoundBank.shared().has(id):
		return
	if who >= 0 and who == _me:
		if AudioMix.air_gain(director.air_here) < THIN:
			_feel(id, db)
		else:
			director.play(id, db + OWN)
		return
	db += loss(at, director._game.call("ship_of", who) if who >= 0 else ship_at(at))
	if db > PlaceSound.SILENT:
		director.play_at(id, at, db)


## With no air, what the player does or takes still comes through gloves and bones.
func _feel(id: String, db: float) -> void:
	if id.begins_with("melee/"):
		return
	var hard: bool = id.begins_with("hit/") or SoundBank.shared().items[id]["radius"] > 3.0
	director.play("felt/shot" if hard else "felt/touch", minf(db, 0.0) + OWN)


## What hulls, walls and thin air take from a noise there, decibels. `ship` is the one it is made in, or -1.
func loss(at: Vector3, ship: int) -> float:
	if ship >= 0 and ship == director.aboard:
		return 0.0
	var db := _place.loss_to(at)
	if ship >= 0 and not _place._ship_open(ship):
		db += PlaceSound.HULL
	# The World bus follows the air round the player's ears, which aboard is not the air outside.
	if director.aboard >= 0 and not _place.room.get("hall", false):
		db += AudioMix.to_db(AudioMix.air_gain(_place.sky))
	return db


## The ship whose rooms, grown by `margin`, hold a drawn point, or -1.
func ship_at(at: Vector3, margin := 0.0) -> int:
	if director.stage == null:
		return -1
	for id: int in director.stage.ships:
		var model: ShipModel = director.stage.ships[id]
		if model.global_position.distance_squared_to(at) < 10000.0 and model.data.room_at(model.to_local(at), margin) != "":
			return id
	return -1


## What a shot met there: "metal", "dirt" or "wall". `ship` is the one it was fired in or at.
func surface(at: Vector3, normal: Vector3, ship: int) -> String:
	if ship >= 0:
		return "metal"
	var world: Variant = director.stage.get_parent().get("world") if director.stage else null
	if world is World and world.surroundings.get("has_ground", false) and _feet._on_ground(world, at):
		if VfxRoot.current == null:
			return "dirt"
		var up := VfxRoot.current.up_at(at)
		# A slab laid on the ground is as high as the ground. Where that is steep it is bare rock.
		var paved := VfxRoot.current.floor_under(at + up * 0.3, 0.6).has("height")
		return "dirt" if up.dot(normal) > 0.86 and not paved else "wall"
	return "wall"


## The player's own hands and body.
func _own(id: String, db := 0.0) -> void:
	if director.stage != null and _me >= 0:
		heard(id, _chest(_me), db, _me)


func _chest(who: int) -> Vector3:
	return director._game.call("transform_of", who) * Vector3(0, 0.4 if who == _me and _how in HELPLESS else 1.15, -0.25)


# What the server says


func on_event(e: Dictionary) -> void:
	if e.get("type") != "Fight":
		return
	var v: Dictionary = e["value"]
	var fresh := _age < SETTLE
	match v["type"]:
		"Doing":
			_busy(v["work"], v["seconds"])
		"Hurt":
			# A wound closed, by whoever's hands. Blood that comes back at once is a bed's doing, or a cell's.
			if not fresh and not _dead and _hurt["bleeding"].count(true) > v["bleeding"].count(true) and v["blood"] - _hurt["blood"] < 0.01:
				_own("care/tie")
			_hurt = v
		"Hands":
			_winded = v["winded"]
		"Kit":
			if not fresh and not _dead and not _kit.is_empty():
				_changed(_kit, v)
			_kit = v
		"Died":
			_dead = true
			_work = []
		"Woke":
			_dead = false
			_deaf = 1.0
			_kit = {}
			_hurt["bleeding"] = []
			director.play("body/wake")
			_own("foot/cloth")
		"Bed":
			_own("use/seat_in", -4.0)
			_own("foot/cloth")
		"Stopped":
			heard("law/hail", _chest(v["by"]), 0.0, v["by"])
		"Wanted" when v["who"] == _me:
			if v["wanted"] != _wanted and not fresh:
				director.play("law/notice" if v["wanted"] else "ui/ok")
			_wanted = v["wanted"]
		"Prison":
			_jailed(v, fresh)
		"Fettle":
			if v["how"] in HELPLESS:
				_guns.erase(v["who"]) # who falls lets go of their gun without a care
			if v["who"] == _me:
				if v["how"] == "Pressing" and _how != "Pressing" and not fresh:
					_own("care/rub")
				_how = v["how"]
				if _how in HELPLESS:
					_work = [] # the server does not say that it stopped
		"Holding":
			_drawn(v["who"], v["gun"][0] if v["gun"] != null else "", fresh)
		"Gun":
			match v["what"]:
				"NothingToLoad":
					heard("gear/pouch", _chest(v["who"]), 0.0, v["who"])
				{"type": "ReloadStarted", ..}:
					heard("gear/pouch" if v["what"].get("from_pack", false) else "foot/cloth", _chest(v["who"]), 0.0, v["who"])
		"Went":
			_blasted(v)


func _busy(work: Variant, seconds: float) -> void:
	if work == null:
		if _work_for == "PatchingSuit" and _left < 0.2:
			_own("care/tie")
		_work = []
		return
	_work_for = work
	_work = CRAWL if work == "Digging" and seconds > LONG else WORK[work]
	_left = seconds
	_step = 0.15


## Something was put on, taken off, painted, bought or stowed.
func _changed(was: Dictionary, now: Dictionary) -> void:
	var ids := func(list: Array) -> Array: return list.map(func(x: Dictionary) -> String: return x["id"])
	var before: Array = ids.call(was["guns"])
	var after: Array = ids.call(now["guns"])
	if after.size() > before.size():
		_own("gear/draw")
	elif after.size() < before.size():
		_own("gear/sling")
	elif range(after.size()).any(func(i: int) -> bool: return after[i] == before[i] and was["guns"][i]["parts"] != now["guns"][i]["parts"]):
		_own("gun/close", -4.0)
	elif ids.call(was["worn"]) != ids.call(now["worn"]):
		_own("gear/plate")
	elif was["paint"] != now["paint"]:
		_own("gear/paint")
	elif was["blade"] != now["blade"] and now["blade"] != null or _stock(now) > _stock(was):
		_own("gear/pouch")


## Small things carried.
static func _stock(kit: Dictionary) -> int:
	var all: int = kit["dressings"] + kit["supplies"]
	for t: Array in kit["thrown"]:
		all += t[1]
	for g: Dictionary in kit["guns"]:
		all += g["spare"] + g["loaded"]
	return all


func _drawn(who: int, gun: String, fresh: bool) -> void:
	var was: Variant = _guns.get(who)
	_guns[who] = gun
	if was == null or was == gun or fresh:
		return
	heard("gear/sling" if gun == "" else "gear/draw", _chest(who), 0.0, who)


func _jailed(v: Dictionary, fresh: bool) -> void:
	var was := _prison
	_prison = {} if v["left"] == null else v
	if fresh:
		return
	if was.is_empty() and not _prison.is_empty():
		director.play("door/ship_close", -6.0)
	elif _prison.is_empty() and not was.is_empty():
		director.play("ui/ok")
	elif not was.is_empty() and v["dug"][v["block"]] > was["dug"][was["block"]] and _work_for == "Digging":
		_work_for = ""
		_own("crate/set", -6.0)


## A blast close by leaves the ears ringing, if there was air to carry it.
func _blasted(v: Dictionary) -> void:
	var ear := get_viewport().get_camera_3d()
	var kind: String = v["kind"]
	if ear == null or v.get("place") == null or not (kind == "shell" or kind.ends_with("frag") or kind.ends_with("flash")):
		return
	var close := 1.0 - ear.global_position.distance_to(v["place"]) / DEAFENED
	if close <= 0.0 or AudioMix.air_gain(director.air_here) < THIN or loss(v["place"], ship_at(v["place"])) < -12.0:
		return
	_deaf = maxf(_deaf, lerpf(0.4, 1.0, close))
	director.play("body/ring", lerpf(-8.0, 0.0, close))


# Each frame


func hear(dt: float, me: Dictionary) -> void:
	_me = me.get("id", -1)
	if _me < 0:
		_quiet(dt)
		return
	_age += dt
	_look -= dt
	if _look < 0.0 and director.stage != null:
		_look = 1.0
		for id: int in _guns.keys():
			if not director.stage.people.has(id):
				_guns.erase(id) # who comes back with another gun did not draw it here
	_toil(dt)
	_bleed(dt)
	_pant(dt, me)
	_deaf = move_toward(_deaf, 0.0, dt / 4.0)
	var dull := maxf(_deaf, clampf(_hurt["blur"], 0.0, 1.0) * 0.7)
	if _how in HELPLESS:
		dull = maxf(dull, 0.85 if _hurt["left"] == null else 0.55)
	_dull(1.0 if _dead else dull, dt)


func _toil(dt: float) -> void:
	if _work.is_empty():
		return
	_left -= dt
	_step -= dt
	if _step > 0.0:
		return
	_step = _work[1] * randf_range(0.85, 1.15)
	var id: String = _work[0].pick_random()
	_own(id, _work[2])
	if id == "mine/pick" and VfxRoot.current:
		var t: Transform3D = director._game.call("transform_of", _me)
		VfxRoot.current.steps.step(t * Vector3(0, 0.7, -0.9), VfxRoot.current.ground_colour(), 0.4, t.basis.y)


## The heart is only heard once a lot of blood is gone. It races, and slows at the very end.
func _bleed(dt: float) -> void:
	var need: float = smoothstep(0.8, 0.5, _hurt["blood"])
	if _how in HELPLESS:
		need = maxf(need, 0.6)
	if need <= 0.02 or _dead:
		_beat = 0.0
		return
	_beat -= dt
	if _beat > 0.0:
		return
	var last: float = smoothstep(25.0, 0.0, _hurt["left"]) if _hurt["left"] != null else 0.0
	_beat = lerpf(lerpf(0.85, 0.52, need), 1.3, last)
	director.play("body/heart", lerpf(-14.0, 0.0, need))


## Out of breath, from running, from holding it to aim, or from lying hurt.
func _pant(dt: float, me: Dictionary) -> void:
	var need := maxf(smoothstep(0.35, 1.0, _winded), smoothstep(0.55, 1.0, director._effort))
	if _how in ["Down", "Pressing"]:
		need = maxf(need, 0.5)
	if _dead or _how == "Still" or me.get("context") != "foot":
		need = 0.0
	if need > 0.02 and _breath == null:
		_breath = LoopLayer.new(self, "foot/breath_hard", false, 1.2, 1.5)
	if _breath:
		_breath.to(need * (0.7 if director.helmet else 0.4), dt, lerpf(0.8, 1.05, need))


func _quiet(dt: float) -> void:
	if _breath:
		_breath.to(0.0, dt)
	_dull(0.0, dt)


## Takes the top off the world: 0 is clear, 1 is gone.
func _dull(much: float, dt: float) -> void:
	var want := OPEN * pow(150.0 / OPEN, clampf(much, 0.0, 1.0))
	if is_equal_approx(want, _cut):
		return
	_cut = lerpf(_cut, want, 1.0 - exp(-dt * (12.0 if want < _cut else 1.5)))
	if absf(_cut - want) < 20.0:
		_cut = want
	_muffle.cutoff_hz = _cut
