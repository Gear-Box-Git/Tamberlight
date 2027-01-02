class_name AtmosphereMath
## CPU copy of the sun path in atmosphere.gdshaderinc, for colouring the DirectionalLight3D.

const AIR := Vector3(0.0032, 0.0029, 0.0026)
const DUST := Vector3(0.104, 0.122, 0.152)
const STORM_GAIN := 60.0


## Share of sunlight reaching `altitude` metres; `sun_sin` is the sine of the sun's elevation. `gain` is how many times
## thicker than the everyday haze a storm is at its worst, and `storm_h` the height it thins out over.
static func sun_transmittance(altitude: float, sun_sin: float, dust: float,
		radius := 200000.0, air_h := 8000.0, dust_h := 2000.0, thickness := 1.0, gain := STORM_GAIN, storm_h := 4950.0) -> Color:
	var h := maxf(altitude, -2000.0)
	var r := radius + h
	var d := thickness * dust_h * 0.001 * _chapman(r / dust_h, h / dust_h, sun_sin)
	if dust > 0.0:
		d += thickness * storm_h * 0.001 * (gain - 1.0) * dust * dust * dust * _chapman(r / storm_h, h / storm_h, sun_sin)
	var a := thickness * air_h * 0.001 * _chapman(r / air_h, h / air_h, sun_sin)
	var shadow := 1.0
	if sun_sin < 0.0:
		var s := sqrt(1.0 - sun_sin * sun_sin)
		shadow = smoothstep(-3000.0, 0.0, h - minf(h, 0.0) - r * sun_sin * sun_sin / (1.0 + s))
	# 0.8: matches the forward-scattering allowance in the shader.
	return Color(exp(-0.8 * DUST.x * d - AIR.x * a) * shadow,
			exp(-0.8 * DUST.y * d - AIR.y * a) * shadow,
			exp(-0.8 * DUST.z * d - AIR.z * a) * shadow)


static func _chapman(x: float, a: float, mu: float) -> float:
	var c := sqrt(PI * 0.5 * x)
	var up := exp(-a) * c / (c * absf(mu) + 1.0)
	if mu >= 0.0:
		return up
	var s := sqrt(maxf(1.0 - mu * mu, 0.0))
	var a0 := a - x * mu * mu / (1.0 + s)
	return maxf(2.0 * sqrt(PI * 0.5 * x * s) * exp(minf(-a0, 12.0)) - up, 0.0)
