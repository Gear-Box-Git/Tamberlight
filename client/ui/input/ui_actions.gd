class_name UiActions
extends RefCounted
## Every action a player can bind, with defaults for keyboard, controller and flight stick.
##
## Bindings are short strings: "key:W", "mouse:left", "pad:a", "pad:lx-", "stick:b1",
## "stick:a0+". A second stick, throttle or pedals have a number, "stick:s2a0+" (UiSticks). "pad:lb+a" means hold LB, press A;
## while LB is held, a plain "pad:a" does nothing if some live action uses that pair.
## Buttons 2 and 9 of a stick (b1, b8) are held for the same purpose. Everything in play needs only eleven buttons
## and a hat, except the radio channel, which is also in the settings under Sound. Godot reports the hat as buttons b11 to b14, so a stick's own twelfth to fifteenth cannot be told from it.

## id: [context, words, keyboard and mouse, controller, flight stick]
const ALL := {
	"wrist": ["any", "Wrist device", "key:Tab", "pad:back", "stick:b6"],
	"menu": ["any", "Menu", "key:Escape", "pad:start", "stick:b7"],
	"chat": ["any", "Type a message", "key:Enter", "pad:lb+right", "stick:b1+b6"],
	"dampeners": ["any", "Inertial dampeners, on or off", "key:Z", "pad:lb+b", "stick:b1+b5"],
	"talk": ["any", "Hold to talk", "key:B", "pad:lb+left", "stick:b1+b7"],
	"radio": ["any", "Hold to talk on the radio", "key:QuoteLeft", "pad:lb+start", "stick:b1+b8"],
	"radio_pick": ["any", "Radio channel", "key:Comma", "pad:rb+back", "stick:b18"],
	"view": ["any", "Change view", "key:V", "pad:rs", "stick:b5"],
	"test_menu": ["any", "Test menu, in the test world", "key:F2", "pad:rb+up", "stick:b16"],
	"report": ["any", "Save a picture of a fault", "key:F8", "pad:rb+down", "stick:b17"],
	"look_up": ["any", "Look up", "key:Up", "pad:ry-", "stick:h0u"],
	"look_down": ["any", "Look down", "key:Down", "pad:ry+", "stick:h0d"],
	"look_left": ["any", "Look left", "key:Left", "pad:rx-", "stick:h0l"],
	"look_right": ["any", "Look right", "key:Right", "pad:rx+", "stick:h0r"],
	"answer": ["any", "Answer someone in a story", "key:Y", "pad:lb+ls", "stick:b8+b5"],
	"systems": ["any", "Ship systems", "key:H", "pad:lb+a", "stick:b1+b4"],
	"look_around": ["any", "Hold to look around", "mouse:middle", "pad:lb+rs", "stick:b1+b3"],
	"zoom_in": ["any", "Outside view closer", "mouse:wheelup", "pad:lb+up", "stick:b8+h0u"],
	"zoom_out": ["any", "Outside view further off", "mouse:wheeldown", "pad:lb+y", "stick:b8+h0d"],

	"foot_forward": ["foot", "Walk forward", "key:W", "pad:ly-", "stick:a1-"],
	"foot_back": ["foot", "Walk back", "key:S", "pad:ly+", "stick:a1+"],
	"foot_left": ["foot", "Step left", "key:A", "pad:lx-", "stick:a0-"],
	"foot_right": ["foot", "Step right", "key:D", "pad:lx+", "stick:a0+"],
	"foot_up": ["foot", "Jump, climb or swim up", "key:Space", "pad:a", "stick:b2"],
	"foot_down": ["foot", "Crouch or swim down", "key:Ctrl", "pad:b", "stick:b3"],
	"foot_run": ["foot", "Run", "key:Shift", "pad:ls", "stick:b4"],
	"foot_roll_left": ["foot", "Roll left while floating", "key:Q", "pad:lb+lx-", "stick:a2-"],
	"foot_roll_right": ["foot", "Roll right while floating", "key:E", "pad:lb+lx+", "stick:a2+"],
	"use": ["foot", "Use or pick up", "key:F", "pad:x", "stick:b0"],
	"bay_other": ["foot", "The other thing to do at a hatch", "key:U", "pad:rb+right", "stick:b8+h0r"],
	"put_down": ["foot", "Put down, or throw", "key:G", "pad:y", "stick:b1+b0"],
	"strap": ["foot", "Strap crate, reload or clear a jam", "key:R", "pad:rb", "stick:b1+b2"],
	"tool_use": ["foot", "Use tool or fire", "mouse:left", "pad:rt+", "stick:b9"],
	"tool_aim": ["foot", "Aim", "mouse:right", "pad:lt+", "stick:b10"],
	"tool_head": ["foot", "Next gun or tool head", "key:T", "pad:up", "stick:b1+b9"],
	"gun_mode": ["foot", "Single shots or automatic", "key:N", "pad:right", "stick:b1+b10"],
	"strike": ["foot", "Strike with a blade, or take down", "key:C", "pad:lb+rb", "stick:b8+b0"],
	"mend": ["foot", "Dress a wound or patch the suit", "key:J", "pad:left", "stick:b8+b3"],
	"shoulder": ["foot", "Outside view over the other shoulder", "key:X", "pad:lb+x", "stick:b8+b2"],
	"lamp": ["foot", "Suit lamp", "key:L", "pad:down", "stick:b8+b6"],
	"helmet": ["foot", "Helmet on or off", "key:K", "pad:lb+down", "stick:b8+b9"],
	"grab": ["foot", "Hold on while floating", "key:Alt", "pad:lb+lt+", "stick:b8+b4"],
	"suit_home": ["foot", "Hold to fly back to the ship", "key:O", "pad:lb+rt+", "stick:b1+h0d"],
	"stop_pay": ["foot", "Stopped by the law: pay", "key:1", "pad:rb+a", "stick:b1+h0u"],
	"stop_talk": ["foot", "Stopped: talk, or give yourself up", "key:2", "pad:rb+b", "stick:b1+h0r"],
	"stop_hide": ["foot", "Stopped: say nothing", "key:3", "pad:rb+x", "stick:b1+h0l"],
	"stop_run": ["foot", "Stopped: run", "key:4", "pad:rb+y", "stick:b1+h0d"],

	"kit": ["foot", "Your gear and backpack", "key:I", "pad:lb+back", "stick:b8+b7"],
	"gun_1": ["foot", "First gun, in hand or away", "key:1", "pad:rb+x", "stick:b1+h0l"],
	"gun_2": ["foot", "Second gun, in hand or away", "key:2", "pad:rb+y", "stick:b1+h0u"],
	"gun_3": ["foot", "Third gun, in hand or away", "key:3", "pad:rb+b", "stick:b1+h0r"],

	"pitch_up": ["pilot", "Nose up", "key:K", "pad:ly+", "stick:a1+"],
	"pitch_down": ["pilot", "Nose down", "key:I", "pad:ly-", "stick:a1-"],
	"yaw_left": ["pilot", "Turn left", "key:J", "pad:lx-", "stick:a2-"],
	"yaw_right": ["pilot", "Turn right", "key:O", "pad:lx+", "stick:a2+"],
	"roll_left": ["pilot", "Roll left", "key:Q", "pad:rb+lx-", "stick:a0-"],
	"roll_right": ["pilot", "Roll right", "key:E", "pad:rb+lx+", "stick:a0+"],
	"throttle_up": ["pilot", "Engines up", "key:Shift", "pad:rt+", "stick:a3-"],
	"throttle_down": ["pilot", "Engines down", "key:Ctrl", "pad:lt+", "stick:a3+"],
	"throttle_cut": ["pilot", "Engines off", "key:X", "pad:b", "stick:b1+b0"],
	"cruise": ["pilot", "Keep this speed", "key:U", "pad:lb+x", "stick:b8+h0l"],
	"speed_limit": ["pilot", "No faster than now, or no limit", "key:6", "pad:lb+rb", "stick:b8+h0r"],
	"boost": ["pilot", "Extra thrust", "key:R", "pad:rb+a", "stick:b1+b2"],
	"push_forward": ["pilot", "Slide forward", "key:W", "pad:lb+ly-", "stick:b1+h0u"],
	"push_back": ["pilot", "Slide back", "key:S", "pad:lb+ly+", "stick:b1+h0d"],
	"push_left": ["pilot", "Slide left", "key:A", "pad:lb+lx-", "stick:b1+h0l"],
	"push_right": ["pilot", "Slide right", "key:D", "pad:lb+lx+", "stick:b1+h0r"],
	"push_up": ["pilot", "Slide up", "key:Space", "pad:a", "stick:b2"],
	"push_down": ["pilot", "Slide down", "key:C", "pad:ls", "stick:b3"],
	"flight_mode": ["pilot", "Work, travel or air", "key:M", "pad:y", "stick:b4"],
	"gear": ["pilot", "Landing gear", "key:G", "pad:down", "stick:b9"],
	"panels": ["pilot", "Heat panels", "key:P", "pad:up", "stick:b8+b10"],
	"lift_engines": ["pilot", "Lift engines", "key:L", "pad:left", "stick:b10"],
	"autoland": ["pilot", "Land for me", "key:N", "pad:lb+down", "stick:b1+b9"],
	"tower": ["pilot", "Call the tower", "key:T", "pad:right", "stick:b8+b9"],
	"leave_seat": ["pilot", "Leave the seat", "key:F", "pad:x", "stick:b1+b10"],
	"fire": ["pilot", "Fire", "mouse:left", "pad:rb+rt+", "stick:b0"],
	"fire_stun": ["pilot", "Fire stunners", "mouse:right", "pad:rb+lt+", "stick:b8+b7"],
	"next_target": ["pilot", "Mark the next ship", "key:3", "pad:rb+y", "stick:b8+b3"],
	"missile": ["pilot", "Launch a missile or torpedo", "key:1", "pad:rb+x", "stick:b8+b0"],
	"decoy": ["pilot", "Throw a decoy", "key:2", "pad:rb+b", "stick:b8+b2"],
	"fight_power": ["pilot", "Power for a fight, or for work", "key:4", "pad:rb+left", "stick:b8+b4"],
	"damper": ["pilot", "Damper, to stop another ship crossing", "key:5", "pad:rb+right", "stick:b8+b6"],

	"drive_forward": ["drive", "Drive forward", "key:W", "pad:rt+", "stick:a1-"],
	"drive_back": ["drive", "Brake, then back up", "key:S", "pad:lt+", "stick:a1+"],
	"drive_left": ["drive", "Steer left", "key:A", "pad:lx-", "stick:a0-"],
	"drive_right": ["drive", "Steer right", "key:D", "pad:lx+", "stick:a0+"],
	"drive_brake": ["drive", "Brake hard", "key:Space", "pad:a", "stick:b2"],
	"drive_lamps": ["drive", "Lamps: off, near and far", "key:L", "pad:down", "stick:b8"],
	"drive_leave": ["drive", "Get out", "key:F", "pad:x", "stick:b0"],

	"gun_fire": ["gunner", "Fire", "mouse:left", "pad:rt+", "stick:b0"],
	"gun_stun": ["gunner", "Fire stunners", "mouse:right", "pad:lt+", "stick:b9"],
	"gun_target": ["gunner", "Mark the next ship", "key:3", "pad:y", "stick:b4"],
	"gun_slow": ["gunner", "Look closer", "key:Shift", "pad:lb", "stick:b2"],
	"gun_leave": ["gunner", "Leave the seat", "key:F", "pad:x", "stick:b1+b10"],
	"gun_next": ["gunner", "Next turret, or let go of it", "key:C", "pad:a", "stick:b3"],

	"seat_leave": ["station", "Stand up", "key:F", "pad:x", "stick:b0"],
	"seat_turret": ["station", "Take a turret", "key:C", "pad:a", "stick:b3"],
	"seat_target": ["station", "Mark the next ship", "key:3", "pad:y", "stick:b4"],
	"seat_decoy": ["station", "Throw a decoy", "key:2", "pad:b", "stick:b9"],
	"seat_torpedo": ["station", "Fire a torpedo", "key:1", "pad:rt+", "stick:b10"],
	"seat_load": ["station", "Load a torpedo", "key:G", "pad:down", "stick:b2"],
	"seat_block_guns": ["station", "Engineer: a block to guns, hold to take one", "key:4", "pad:rb+x", "stick:b1+h0u"],
	"seat_block_shield": ["station", "Engineer: a block to the shield, hold to take one", "key:5", "pad:rb+y", "stick:b1+h0r"],
	"seat_block_engines": ["station", "Engineer: a block to engines, hold to take one", "key:6", "pad:rb+ls", "stick:b1+h0d"],
	"seat_block_drive": ["station", "Engineer: a block to the long drive, hold to take one", "key:7", "pad:rb+rs", "stick:b1+h0l"],
	"seat_block_air": ["station", "Engineer: a block to air, hold to take one", "key:8", "pad:rb+lt+", "stick:b1+b0"],
	"seat_block_cooling": ["station", "Engineer: a block to cooling, hold to take one", "key:9", "pad:rb+rt+", "stick:b1+b2"],
}

## Work, but nothing in the game answers to them yet. Left out of settings and hints. None now: stunners are sold at a dock.
const NOT_YET := []

## Keyboard-only layouts for one hand. A test checks that every action has a key here.
const LEFT_HAND := {
	# Nothing is left within reach, and these two are for looking for faults, not for playing.
	"test_menu": "key:Insert", "report": "key:Home", "radio": "key:PageDown", "radio_pick": "key:Backspace",
	"wrist": "key:Tab", "menu": "key:Escape", "chat": "key:F1", "talk": "key:F2", "view": "key:F3",
	"look_up": "key:T", "look_down": "key:G", "look_left": "key:F", "look_right": "key:H",
	"look_around": "key:F12", "zoom_in": "key:F10", "zoom_out": "key:F11", "shoulder": "key:6",
	"foot_forward": "key:W", "foot_back": "key:S", "foot_left": "key:A", "foot_right": "key:D",
	"foot_up": "key:Space", "foot_down": "key:Ctrl", "foot_run": "key:Shift", "use": "key:E",
	"put_down": "key:Q", "bay_other": "key:Delete", "strap": "key:R", "tool_use": "key:C", "tool_aim": "key:X",
	"tool_head": "key:1", "lamp": "key:2", "foot_roll_left": "key:3", "foot_roll_right": "key:4",
	"gun_mode": "key:B", "strike": "key:V", "mend": "key:Z",
	"helmet": "key:CapsLock", "grab": "key:Alt", "suit_home": "key:F4",
	"stop_pay": "key:F5", "stop_talk": "key:F6", "stop_hide": "key:F7", "stop_run": "key:F8",
	"kit": "key:QuoteLeft", "gun_1": "key:F5", "gun_2": "key:F6", "gun_3": "key:F7",
	"pitch_up": "key:S", "pitch_down": "key:W", "yaw_left": "key:A", "yaw_right": "key:D",
	"roll_left": "key:Q", "roll_right": "key:E", "throttle_up": "key:Shift", "throttle_down": "key:Ctrl",
	"throttle_cut": "key:Alt", "boost": "key:B", "cruise": "key:F6", "speed_limit": "key:ScrollLock", "push_forward": "key:R", "push_back": "key:V", "push_left": "key:Z",
	"push_right": "key:C", "push_up": "key:Space", "push_down": "key:X", "flight_mode": "key:1",
	"gear": "key:2", "panels": "key:3", "lift_engines": "key:4", "dampeners": "key:5",
	"autoland": "key:F4", "tower": "key:F5", "leave_seat": "key:CapsLock",
	"answer": "key:End", "systems": "key:F9", "fire": "key:QuoteLeft", "fire_stun": "key:Pause", "next_target": "key:6", "missile": "key:F7", "decoy": "key:F8", "fight_power": "key:Delete", "damper": "key:PageUp",
	"gun_fire": "key:Space", "gun_stun": "key:X", "gun_target": "key:R", "gun_slow": "key:Shift", "gun_leave": "key:CapsLock", "gun_next": "key:C",
	"drive_forward": "key:W", "drive_back": "key:S", "drive_left": "key:A", "drive_right": "key:D", "drive_brake": "key:Space", "drive_lamps": "key:2", "drive_leave": "key:E",
	"seat_leave": "key:E", "seat_turret": "key:C", "seat_target": "key:R", "seat_decoy": "key:X", "seat_torpedo": "key:Space", "seat_load": "key:Q",
	"seat_block_guns": "key:1", "seat_block_shield": "key:2", "seat_block_engines": "key:3", "seat_block_drive": "key:4", "seat_block_air": "key:6", "seat_block_cooling": "key:W",
}
const RIGHT_HAND := {
	"test_menu": "key:F2", "report": "key:F8", "radio": "key:Ctrl", "radio_pick": "key:F1",
	"wrist": "key:Backspace", "menu": "key:Delete", "chat": "key:Enter", "talk": "key:Insert", "view": "key:End",
	"look_up": "key:Up", "look_down": "key:Down", "look_left": "key:Left", "look_right": "key:Right",
	"look_around": "key:Home", "zoom_in": "key:PageUp", "zoom_out": "key:PageDown", "shoulder": "key:Y",
	"foot_forward": "key:I", "foot_back": "key:K", "foot_left": "key:J", "foot_right": "key:L",
	"foot_up": "key:Space", "foot_down": "key:M", "foot_run": "key:N", "use": "key:O",
	"put_down": "key:U", "bay_other": "key:6", "strap": "key:P", "tool_use": "key:Semicolon", "tool_aim": "key:Apostrophe",
	"tool_head": "key:BracketLeft", "lamp": "key:BracketRight", "foot_roll_left": "key:9", "foot_roll_right": "key:0",
	"gun_mode": "key:8", "strike": "key:H", "mend": "key:Comma",
	"helmet": "key:7", "grab": "key:Slash", "suit_home": "key:Period",
	"kit": "key:BackSlash", "gun_1": "key:F7", "gun_2": "key:F10", "gun_3": "key:F11",
	"stop_pay": "key:Equal", "stop_talk": "key:F7", "stop_hide": "key:F10", "stop_run": "key:F11",
	"pitch_up": "key:K", "pitch_down": "key:I", "yaw_left": "key:J", "yaw_right": "key:L",
	"roll_left": "key:U", "roll_right": "key:O", "throttle_up": "key:P", "throttle_down": "key:Semicolon",
	"throttle_cut": "key:Apostrophe", "boost": "key:BracketLeft", "cruise": "key:F5", "speed_limit": "key:F4", "push_forward": "key:Y", "push_back": "key:H", "push_left": "key:N",
	"push_right": "key:Comma", "push_up": "key:Space", "push_down": "key:M", "flight_mode": "key:7",
	"gear": "key:8", "panels": "key:9", "lift_engines": "key:0", "dampeners": "key:Minus",
	"autoland": "key:Equal", "tower": "key:Period", "leave_seat": "key:Slash",
	"answer": "key:F9", "systems": "key:F12", "fire": "key:BracketRight", "fire_stun": "key:BackSlash", "next_target": "key:6", "missile": "key:F10", "decoy": "key:F11", "fight_power": "key:F7", "damper": "key:F6",
	"gun_fire": "key:Space", "gun_stun": "key:M", "gun_target": "key:P", "gun_slow": "key:N", "gun_leave": "key:Slash", "gun_next": "key:K",
	"drive_forward": "key:I", "drive_back": "key:K", "drive_left": "key:J", "drive_right": "key:L", "drive_brake": "key:Space", "drive_lamps": "key:BracketRight", "drive_leave": "key:O",
	"seat_leave": "key:O", "seat_turret": "key:K", "seat_target": "key:P", "seat_decoy": "key:M", "seat_torpedo": "key:Space", "seat_load": "key:U",
	"seat_block_guns": "key:6", "seat_block_shield": "key:7", "seat_block_engines": "key:8", "seat_block_drive": "key:9", "seat_block_air": "key:0", "seat_block_cooling": "key:Equal",
}

const CONTEXT_WORDS := {"any": "Everywhere", "foot": "On foot", "pilot": "Flying", "drive": "Driving", "gunner": "At a turret", "station": "In another seat aboard"}


static func words(id: String) -> String:
	return ALL[id][1] if ALL.has(id) else id


static func default_for(id: String, device: String, layout := "standard") -> String:
	match device:
		"keys":
			if layout == "left": return LEFT_HAND[id]
			if layout == "right": return RIGHT_HAND[id]
			return ALL[id][2]
		"pad": return ALL[id][3]
		"stick": return ALL[id][4]
	return ""


## True when both actions can be live at the same moment.
static func share_context(a: String, b: String) -> bool:
	# No gun changes hands while the law waits for an answer, and nobody is stopped who floats.
	var never := ["gun_1", "gun_2", "gun_3", "suit_home"]
	if a.begins_with("stop_") and b in never or b.begins_with("stop_") and a in never:
		return false
	var ca: String = ALL[a][0]
	var cb: String = ALL[b][0]
	return ca == cb or ca == "any" or cb == "any"
