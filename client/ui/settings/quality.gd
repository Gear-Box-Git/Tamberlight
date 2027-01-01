class_name Quality
extends RefCounted
## How good the picture should look. Anything that draws reads its part here, so one choice in
## the settings reaches the whole game.
##
##   Quality.level("sky")                    0 Low, 1 Medium, 2 High, 3 Ultra
##   Quality.follow(self, _apply_quality)    calls it now and after every change
##
## A level must never change what a player can make out: smoke, dust, cloud and fog hide the
## same amount at every level, and ships, people, crates, cover and landing lights are drawn
## from the same distance. Levels change smoothness, sharpness and decoration.

signal changed

const LEVELS: Array[String] = ["low", "medium", "high", "ultra"]
const PARTS: Array[String] = ["shadows", "lighting", "detail", "effects", "sky", "textures"]

## What each preset sets, in the order of LEVELS. A part is stored as "q_" and its name.
const PRESETS := {
	"q_shadows": ["low", "medium", "high", "ultra"],
	"q_lighting": ["low", "medium", "high", "ultra"],
	"q_detail": ["low", "medium", "high", "ultra"],
	"q_effects": ["low", "medium", "high", "ultra"],
	"q_sky": ["low", "medium", "high", "ultra"],
	"q_textures": ["medium", "high", "ultra", "ultra"],
	"smoothing": ["fast", "smooth", "smooth", "best"],
	"render_scale": [0.7, 0.9, 1.0, 1.0],
}

const ANISOTROPY := [Viewport.ANISOTROPY_2X, Viewport.ANISOTROPY_4X, Viewport.ANISOTROPY_8X, Viewport.ANISOTROPY_16X]
const MESH_ERROR := [4.0, 2.0, 1.0, 0.5] ## pixels a simpler mesh may be off by
const SUN_MAP := [2048, 4096, 4096, 8192]
const LAMP_MAP := [2048, 4096, 4096, 8192]
## Lamps share that map in this many equal parts; a point of light takes two. With parts of several sizes, as Godot has
## them, lamps that all want the largest take it from each other twice a second, and draw their shadows anew each time.
## The same happens with too few parts, so no level may light more shadows than this at once.
const LAMP_PARTS := 16
## Low takes hard edges: its smoothing cannot blend the dots that a cheap soft edge is made of.
const SHADOW_FILTER := [RenderingServer.SHADOW_QUALITY_HARD, RenderingServer.SHADOW_QUALITY_SOFT_LOW,
	RenderingServer.SHADOW_QUALITY_SOFT_MEDIUM, RenderingServer.SHADOW_QUALITY_SOFT_ULTRA]

## Slower than this on the graphics card, in milliseconds, for SLOW_FOR seconds: one preset down.
const SLOW_MS := 21.0
const SLOW_FOR := 8.0

static var _filter := -1  # soft shadows as Godot was last told
static var _shared: Quality

var opts: UiSettings
var card := "" ## name of the graphics card
var card_type := RenderingDevice.DEVICE_TYPE_OTHER
var _setting := false
var _followers: Array = [] ## [instance id of a node, Callable]
var _slow := 0.0


func _init(settings: UiSettings, name := "", type := RenderingDevice.DEVICE_TYPE_OTHER) -> void:
	opts = settings
	card = name
	card_type = type
	_apply_preset()
	opts.changed.connect(_on_setting)


static func shared() -> Quality:
	if _shared == null:
		_shared = Quality.new(UiSettings.shared(), RenderingServer.get_video_adapter_name(), RenderingServer.get_video_adapter_type())
		for arg in OS.get_cmdline_user_args():
			if arg.begins_with("--quality="): # for taking pictures: not saved unless something else is
				_shared.opts.set_value("graphics", arg.trim_prefix("--quality="))
	return _shared


static func level(part: String) -> int:
	return shared().of(part)


static func follow(node: Node, apply: Callable) -> void:
	apply.call()
	shared()._forget_freed()
	shared()._followers.append([node.get_instance_id(), apply])


func _forget_freed() -> void:
	_followers = _followers.filter(func(f: Array) -> bool: return is_instance_id_valid(f[0]))


func _tell() -> void:
	_forget_freed()
	for f in _followers.duplicate():
		if is_instance_id_valid(f[0]): # one follower may free another
			f[1].call()
	changed.emit()


func of(part: String) -> int:
	return LEVELS.find(opts.get_value("q_" + part))


## The preset in use, or "custom".
func preset() -> String:
	var p: String = opts.get_value("graphics")
	return LEVELS[automatic()] if p == "auto" else p


## The level "Choose for me" gives this computer: a guess from the card's name, or lower if the
## guess turned out too slow on this same card.
func automatic() -> int:
	var guess := pick(card, card_type)
	return mini(guess, opts.auto_level) if opts.auto_card == card and opts.auto_level >= 0 else guess


## A first guess from the name of the graphics card. Unknown cards start in the middle.
static func pick(name: String, type: int) -> int:
	if type == RenderingDevice.DEVICE_TYPE_CPU or name.to_lower().contains("llvmpipe"):
		return 0
	var n := name.to_upper()
	var small := 1 if n.contains("LAPTOP") or n.contains("MAX-Q") or n.contains("MOBILE") else 0
	var m := _find(n, "RTX\\s*(\\d)0(\\d)0")
	if m != null: # generation and size: 3060 is 3 and 6
		var size := int(m.get_string(2)) - small
		var gen := int(m.get_string(1))
		if size >= 8 and gen >= 3 or size >= 7 and gen >= 4: return 3
		return 2 if size >= 6 else 1
	m = _find(n, "GTX\\s*(\\d+)")
	if m != null:
		var number := int(m.get_string(1))
		if number in [1070, 1080]: return 2 # as fast as an RTX 2060, without ray tracing
		return 1 if number >= 1060 or number == 980 else 0
	m = _find(n, "RX\\s*(\\d{4})")
	if m != null:
		var number := int(m.get_string(1)) % 1000 - small * 100
		var gen := int(m.get_string(1)) / 1000
		if gen >= 6 and gen <= 7 and number >= 800 or gen >= 9 and number >= 70: return 3
		if gen >= 6 and gen <= 7 and number >= 600 or gen >= 9: return 2
		return 1
	if _find(n, "RX\\s*(5[789]0|VEGA|480)") != null: return 1
	m = _find(n, "ARC.*\\b([AB])(\\d)\\d0")
	if m != null:
		return 2 if m.get_string(1) == "B" or int(m.get_string(2)) >= 7 else 1
	if type == RenderingDevice.DEVICE_TYPE_INTEGRATED_GPU: return 0
	return 1


static func _find(text: String, pattern: String) -> RegExMatch:
	return RegEx.create_from_string(pattern).search(text)


func _on_setting(key: String) -> void:
	if _setting: return
	if key == "graphics":
		_apply_preset()
	elif PRESETS.has(key):
		_setting = true
		opts.set_value("graphics", "custom")
		_setting = false
	else:
		return
	_tell()


func _apply_preset() -> void:
	var i := LEVELS.find(preset())
	if i < 0: return
	_setting = true
	for key: String in PRESETS:
		opts.set_value(key, PRESETS[key][i])
	_setting = false


## Call every frame while playing, with the graphics card's own time for the last one. Only
## "Choose for me" ever changes by itself, and only downwards. True when it just did.
func watch(gpu_ms: float, dt: float) -> bool:
	_slow = _slow + dt if gpu_ms > SLOW_MS else maxf(0.0, _slow - dt)
	if _slow < SLOW_FOR or opts.get_value("graphics") != "auto" or automatic() == 0:
		return false
	_slow = 0.0
	opts.auto_level = automatic() - 1
	opts.auto_card = card
	_apply_preset()
	opts.save_file()
	_tell()
	return true


## The parts that belong to the whole picture rather than to something in it.
func apply_to(v: Viewport) -> void:
	var size: float = opts.get_value("render_scale")
	var smoothing: String = opts.get_value("smoothing")
	v.scaling_3d_scale = size
	v.screen_space_aa = Viewport.SCREEN_SPACE_AA_SMAA if smoothing == "fast" else Viewport.SCREEN_SPACE_AA_DISABLED
	if RenderingServer.get_current_rendering_method() == "forward_plus":
		v.use_taa = smoothing == "smooth" or (smoothing == "best" and size > 1.0)
		if smoothing == "best" and size <= 1.0:
			v.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR2
		else:
			v.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR if size < 1.0 else Viewport.SCALING_3D_MODE_BILINEAR
	v.anisotropic_filtering_level = ANISOTROPY[of("textures")]
	v.mesh_lod_threshold = MESH_ERROR[of("detail")]
	var s := of("shadows")
	v.positional_shadow_atlas_size = LAMP_MAP[s]
	for quarter in 4:
		v.set_positional_shadow_atlas_quadrant_subdiv(quarter, Viewport.SHADOW_ATLAS_QUADRANT_SUBDIV_4)
	RenderingServer.directional_shadow_atlas_set_size(SUN_MAP[s], s < 3)
	if _filter != SHADOW_FILTER[s]:  # saying the same again makes Godot throw away every shader it has made
		_filter = SHADOW_FILTER[s]
		RenderingServer.directional_soft_shadow_filter_set_quality(_filter)
		RenderingServer.positional_soft_shadow_filter_set_quality(_filter)
