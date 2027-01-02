class_name Soften
extends RefCounted
## The player's "Soften bright flashes". Every effect that flashes or flickers asks here. With it on,
## nothing jumps in brightness more than about three times a second: a flash is much dimmer and swells
## and fades, and a flicker holds steady. With it off nothing is changed.

## Share of a flash's brightness that is left.
const DIM := 0.3
## Seconds to swell, and to fade.
const RISE := 0.12
const FALL := 0.35
## A source that fires again within this many seconds stays lit instead of flashing again. Longer than a
## third of a second, which is what keeps it under three a second.
const HOLD := 0.36


static func on() -> bool:
	return UiSettings.shared().get_value("flashes")


## How bright one softened light or glow is now, 0 to 1. Feed it each time it would have flashed.
class Glow:
	extends RefCounted
	var level := 0.0
	var fall := Soften.FALL
	var _hold := 0.0

	func feed(hold := Soften.HOLD) -> void:
		_hold = maxf(_hold, hold)

	func step(dt: float) -> float:
		var up := _hold > 0.0
		_hold -= dt
		level = move_toward(level, 1.0 if up else 0.0, dt / (Soften.RISE if up else fall))
		return level

	func done() -> bool:
		return _hold <= 0.0 and level <= 0.0
