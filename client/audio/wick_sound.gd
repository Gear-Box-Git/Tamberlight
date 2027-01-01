class_name WickSound
extends SoundPart
## The Wick drive from inside: each system stopping, one thin note, nothing, and the first pump starting
## again. ShipSound fades the systems themselves. Onlookers hear nothing, for space is between them.
## Does nothing in a game without the drive. See docs/WICK_DRIVE.md.

## Lights still out this long after a crossing, seconds.
const HOLD := 1.6

var _loops: Dictionary[String, LoopLayer] = {}
var _ship := -1
var _dimmed := 0.0
var _rising := false
var _arriving := 0.0
var _snuffed := 0.0
var _hushing := false
var _pulse := 0.0


func forget() -> void:
	_ship = -1


func on_event(e: Dictionary) -> void:
	match str(e.get("type", "")):
		"Wick" when int(e["ship"]) == director.aboard:
			_rising = false
			if str(e["news"]) in ["Crossed", "Short"]:
				_arriving = HOLD
			else:
				_snuff()
		"EmberRead":
			_play("wick/ember", -4.0)


func hear(dt: float, me: Dictionary) -> void:
	var ship := director.ships.get(director.aboard) as ShipSound
	var seen: Variant = ship._state.get("ship") if ship else null
	var now := float(seen.get("dimmed", 0.0)) if seen is Dictionary else 0.0
	_snuffed = maxf(_snuffed - dt, 0.0)
	if director.aboard != _ship:
		_ship = director.aboard
		_dimmed = now
	if now > _dimmed:
		_rising = _arriving <= 0.0 and _snuffed <= 0.0
		if _rising:
			for system: String in ShipSound.WICK_STOPS:
				var at: float = ShipSound.WICK_STOPS[system]
				if _dimmed <= at and now > at:
					_play("wick/down", -4.0)
	elif now < _dimmed:
		# Another course, or none, puts it out as well, and no news comes of that.
		if _rising and now <= 0.0:
			_snuff()
		_rising = false
	_dimmed = now
	if _arriving > 0.0:
		_arriving -= dt
		if _arriving <= 0.0:
			_play("wick/arrive", -7.0)
	var left := now if _rising else 0.0
	# The hum of the warming rod gives way to the glass as the last systems go.
	_layer("wick/warm", smoothstep(0.0, 0.1, left) * (1.0 - smoothstep(0.6, 0.95, left)) * 0.5, dt)
	_layer("wick/glass", smoothstep(0.35, 1.0, left) * 0.7, dt)
	_strain(me.get("wick"), dt)
	# Nothing else is left to hear but yourself. A helmet's own breath is the director's.
	_layer("foot/breath_calm", smoothstep(0.7, 1.0, left) * 0.3, dt)
	_hush(left, dt)


## A flame outside its ring knocks on the glass: the further gone the grip, the quicker. A flame that the
## computer keeps never does.
func _strain(wick: Variant, dt: float) -> void:
	var flame: Variant = wick.get("flame") if wick is Dictionary else null
	if not flame is Dictionary or not flame.get("in_hand", false) or flame.get("inside", true):
		_pulse = 0.0
		return
	_pulse -= dt
	if _pulse <= 0.0:
		_pulse = lerpf(0.28, 0.7, float(flame.get("grip", 1.0)))
		_play("wick/strain", -8.0 if wick.get("damped") is Dictionary else -14.0)


## The theme of the port you left must not play over the quiet. Once it fades it is over.
func _hush(left: float, dt: float) -> void:
	var music := director._music
	_hushing = music.playing and (_hushing or left > 0.0)
	if _hushing:
		music.volume_db -= 6.0 * dt
		if music.volume_db < -50.0:
			music.stop()


func _snuff() -> void:
	if _snuffed <= 0.0:
		_play("wick/snuffed", -3.0)
	_snuffed = 1.0


func _play(id: String, db: float) -> void:
	if SoundBank.shared().has(id):
		director.play(id, db)


func _layer(id: String, level: float, dt: float) -> void:
	if not _loops.has(id):
		if level <= LoopLayer.SILENT or not SoundBank.shared().has(id):
			return
		_loops[id] = LoopLayer.new(self, id, false, 2.0, 0.08)
	_loops[id].to(level, dt)
