class_name AudioMix
extends RefCounted
## The rules of what can be heard, as plain arithmetic with no nodes, so they can be tested.
## Gains are linear, 0 to 1. Air density is in kg/m3.

const SEA_AIR := 1.2
## Below this there is not enough air to carry any sound.
const NO_AIR := 0.0002


## How well air of this density carries sound. Zero in vacuum, 1 in thick air, always rising.
static func air_gain(density: float) -> float:
	if density <= NO_AIR:
		return 0.0
	return minf(sqrt((density - NO_AIR) / (SEA_AIR - NO_AIR)), 1.0)


## Thin air also loses the high notes first.
static func air_cutoff(density: float) -> float:
	return lerpf(500.0, 18000.0, pow(air_gain(density), 1.5))


## Sound from another ship or place, which must cross the air at both ends.
static func outside_gain(density_here: float, density_there: float) -> float:
	return air_gain(minf(density_here, density_there))


## Idle, middle and full engine layers. Their squares always add up to 1 while lit, because the
## recordings are unrelated noise.
static func engine_layers(throttle: float) -> Vector3:
	var t := clampf(throttle, 0.0, 1.0)
	if t < 0.5:
		var a := t / 0.5 * PI / 2
		return Vector3(cos(a), sin(a), 0)
	var b := (t - 0.5) / 0.5 * PI / 2
	return Vector3(0, cos(b), sin(b))


static func pressure(density: float, speed: float) -> float:
	return 0.5 * maxf(density, 0.0) * speed * speed


## Rush of air over the hull: silent in space, full at about 20 kPa.
static func roar(density: float, speed: float) -> float:
	return clampf(pow(pressure(density, speed) / 20000.0, 0.45), 0.0, 1.0) * smoothstep(NO_AIR, 0.004, density)


## The first thing heard coming down: a thin whistle that gives way to the roar.
static func whistle(density: float, speed: float) -> float:
	return smoothstep(30.0, 600.0, pressure(density, speed)) * (1.0 - smoothstep(0.03, 0.3, density))


## Re-entry rumble. Needs both a hot hull and air pushing on it.
static func entry(density: float, speed: float, skin_temp: float) -> float:
	return smoothstep(700.0, 1700.0, skin_temp) * smoothstep(50.0, 2500.0, pressure(density, speed))


static func to_db(gain: float) -> float:
	return linear_to_db(maxf(gain, 0.0001))
