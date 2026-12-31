class_name VfxFirstUse
extends Node3D
## Draws every effect once while the curtain is still down over a new game. The graphics card's programs that
## only turn up when something is first drawn are then ready, and the first landing or entry does not stutter.
## Add it to the camera. It goes away by itself.

const FRAMES := 4
const EVERYTHING := {"throttle": 1.0, "lift": 1.0, "panels": 1.0, "skin_temp": 1700.0, "air_density": 0.5,
	"height": 6.0, "speed": 2000.0, "velocity": Vector3(0, 0, -2000)}

static var _done := false

var _ship := ShipVfx.new()
var _bursts := BurstVfx.new()
var _steps := FootVfx.new()
var _left := FRAMES


## Once is enough for as long as the game runs.
static func wanted() -> bool:
	return not _done


func _ready() -> void:
	_done = true
	position = Vector3(0, 0, -60)
	for n: Node3D in [_ship, _bursts, _steps]:
		add_child(n)
	var bare := Node3D.new()
	_ship.add_child(bare)
	_ship.quality = VfxRoot.current.quality if VfxRoot.current else 2
	_ship.setup(bare)
	_bursts.sparks(global_position, Vector3.UP, 1.0, Vector3.DOWN)
	_bursts.dust(global_position, Vector3.UP, 2.0, 1.0, Color.WHITE)
	_bursts.air(global_position, Vector3.UP, 1.0)
	_steps.step(global_position)


func _process(delta: float) -> void:
	_ship.update(EVERYTHING, delta)
	_left -= 1
	if _left < 0:
		queue_free()
