class_name EnginePoint
extends Marker3D
## The middle of a nozzle's mouth. -Z is the way the flame goes. Hang flames, sound and dust here.

## "main", "lift" or "small".
var kind: StringName
## Radius of the mouth, metres.
var radius: float
## Share of the thrust within its kind.
var thrust: float
