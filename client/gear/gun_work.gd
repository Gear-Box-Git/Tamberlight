## The right hand off the grip, working the lever or the bolt of a gun that is worked by hand. It goes where the piece
## is, each frame, so the two cannot come apart. Points are in the gun's own space, as in gun_loading.gd.
class_name GunWork
extends RefCounted

## Seconds for the hand to get back to the grip once the piece is home, and after it was called off.
const BACK := 0.12
## And to get from one thing to the next when a shot comes early, or the gun goes down.
const TURNS_TO := 0.1
## The right palm on the grip, as the rig has it.
const ON_GRIP := Vector3(0.03, 0.0, 0.0)
## Where the palm is on a piece, in the piece's own space, the way of the fingers and of the palm, how much the hand
## turns with it (a wrist goes no further, and the gun would give way), and how far out to the right it goes round the gun on the way there, metres.
const HOLDS := {
	"lever": [Vector3(0.027, -0.045, 0.19), Vector3(0, -0.1, -1), Vector3(-1, 0, 0), 0.6, 0.0],
	"bolt_handle": [Vector3(0.072, -0.026, 0.034), Vector3(-0.35, 0.1, -0.93), Vector3(-0.9, -0.3, 0.3), 0.5, 0.03],
}

var away := 0.0 ## 0 with the hand on the grip, 1 at `hand`
var hand := ON_GRIP ## the middle of the palm
var fingers := Vector3.FORWARD
var palm := Vector3.LEFT

var _gun: GunModel
var _hold: Array = []
var _piece := ""
var _starts := 0.0 ## when the piece begins to move, and when it is home, in seconds of its own move
var _ends := 0.0
var _busy := false
var _from := 0.0 ## how far the hand was from the grip already
var _was: Array = [] ## the hand before it was sent elsewhere
var _turned := 1.0


func _init(gun: GunModel) -> void:
	_gun = gun
	_hold = HOLDS.get(GunModel.BY_HAND.get(gun.id, ""), [])


## The piece has just been set going.
func begin(piece: String, starts: float, ends: float) -> void:
	if _hold.is_empty():
		return
	_from = away
	_send()
	_piece = piece
	_starts = starts
	_ends = ends
	_busy = true


## The hand is wanted elsewhere. The piece goes home first, under it.
func call_off() -> void:
	if not _busy:
		return
	_gun.settle(_piece, TURNS_TO)
	begin(_piece, 0.0, TURNS_TO * 0.5)


## Another gun comes into the hands before this one was let go.
func carry_on(from: GunWork) -> void:
	away = from.away
	hand = from.hand
	fingers = from.fingers
	palm = from.palm
	_send()


func _send() -> void:
	_was = [away, hand, fingers, palm]
	_turned = 0.0 if away > 0.0 else 1.0


func step(dt: float) -> void:
	var to := 0.0
	var at: Array = [hand, fingers, palm]
	if _busy:
		var t := _gun.moved_for(_piece) + dt # the piece moves on by this much before anyone sees it
		if t < 0.0 or t >= _ends + BACK:
			_busy = false
		else:
			var piece := _gun.piece_at(_piece, t)
			to = (lerpf(_from, 1.0, smoothstep(0.0, _starts, t)) if t < _starts else 1.0) * (1.0 - smoothstep(_ends, _ends + BACK, t))
			var turn := Quaternion.IDENTITY.slerp(piece.basis.get_rotation_quaternion(), _hold[3])
			at = [piece * (_hold[0] as Vector3), turn * (_hold[1] as Vector3).normalized(), turn * (_hold[2] as Vector3).normalized()]
			at[0] = at[0] + Vector3.RIGHT * _hold[4] * (1.0 - to)
	_turned = minf(1.0, _turned + dt / TURNS_TO)
	if _turned < 1.0:
		var k := smoothstep(0.0, 1.0, _turned)
		to = lerpf(_was[0], to, k)
		at = [(_was[1] as Vector3).lerp(at[0], k), (_was[2] as Vector3).slerp(at[1], k), (_was[3] as Vector3).slerp(at[2], k)]
	away = to
	hand = at[0]
	fingers = at[1]
	palm = at[2]
