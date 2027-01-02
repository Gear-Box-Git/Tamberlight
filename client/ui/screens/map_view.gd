class_name UiMapView
extends Control
## The Tamber system, drawn as a chart: positions are for reading, not to scale.
## Used full size by the map screen and small on the wrist.

signal selected(id: String)
signal accepted(id: String)

const DESIGN := Vector2(1440, 810)
const PLANET := Vector2(572, 432)
const STAR := Vector2(90, 187)

## id: [name, line, position, radius (0 = station), label offset, label side, description]
## Label side: "r" starts at the offset, "l" ends there, "c" is centred on it.
const PLACES := {
	"ondra": ["Ondra", "Gas giant, fuel in the clouds", Vector2(572, 432), 74.0, Vector2(-5, -141), "r", "A ringed gas giant. Ships with scoops skim fuel from its clouds."],
	"oru": ["Oru", "Deserts and Vantry", Vector2(324, 552), 36.0, Vector2(-39, -33), "l", "A dry moon with one big city, old canyons and a buried first colony."],
	"vantry": ["Vantry", "City and port", Vector2(343, 574), 0.0, Vector2(14, 14), "r", "The big city on Oru, dug into a canyon wall. Its tower gives you a pad to land on."],
	"sill": ["Sill", "Ice and geysers", Vector2(913, 282), 28.0, Vector2(54, -11), "r", "An ice moon with blue dusk, deep crevasses, and Sill Camp: a strip of swept ice, a clinic, and a bar with a stove."],
	"hale": ["Hale", "Mines and a prison", Vector2(985, 481), 21.0, Vector2(25, 37), "r", "A small grey moon of mines and scrapyards, with the prison below."],
	"corrin": ["Corrin Ring", "Docks and home hangars", Vector2(744, 496), 0.0, Vector2(-2, 43), "c", "The big wheel above Ondra. Most ships pass through here."],
	"lantern": ["Lantern Gardens", "Gardens in the sky", Vector2(339, 428), 0.0, Vector2(-27, -13), "l", "Three glass drums full of gardens."],
	"ostrell": ["Ostrell Bastion", "Patrols from here", Vector2(420, 300), 0.0, Vector2(-77, -13), "l", "A low stepped fortress. The patrols start here."],
	"patience": ["Wreck of the Patience", "Dead ship, hangar open", Vector2(637, 238), 0.0, Vector2(14, -12), "r", "A dead carrier 300 m long, with her lights still on. Ships can land in her starboard hangar."],
	"reefwright": ["Reefwright shell", "A grown station", Vector2(817, 153), 0.0, Vector2(14, -11), "r", "A grown spiral. Its newest chamber is the harbour."],
	"harrow": ["Harrow refinery", "Furnaces and a fuel pump", Vector2(885, 604), 0.0, Vector2(-45, 24), "r", "Furnace domes on a rock, with a pier for ore ships."],
	"picket": ["Picket 9", "Customs post", Vector2(655, 622), 0.0, Vector2(14, -11), "r", "A small customs post on its own. Ships dock at its arm, and it has no fuel pump."],
	"grindstone": ["The Grindstone", "Asteroid belt, no patrols", Vector2(1108, 653), 0.0, Vector2(-224, 35), "r", "A rich belt that nobody polices. Go with friends. The course leads to False Bottom, a station among the rocks."],
}
## The id of a place by its name, or "".
static func id_of(name: String) -> String:
	for id: String in PLACES:
		if PLACES[id][0] == name: return id
	return ""


## The mark for a place as `UiState.destination` has it: its own, or else that of its moon.
static func mark_of(place: Dictionary) -> String:
	var own := id_of(str(place.get("name", "")))
	return own if own != "" else str(place.get("at", ""))


## What is known of a place now. A trip to a moon's city is a trip to the moon.
static func live(s: UiState, id: String) -> Dictionary:
	var own: Dictionary = s.places.get(id, {})
	return own.merged(s.places.get("oru", {})) if id == "vantry" else own


## Whether anybody can go there. The chart also names places that are not built yet; the world lists those that are.
static func is_open(s: UiState, id: String) -> bool:
	return s.sites.is_empty() or PLACES[id][3] > 0.0 or id == s.here \
		or s.sites.any(func(p: Dictionary) -> bool: return p["name"] == PLACES[id][0] or p["at"] == id)


## The stations in open space with no mark of their own. They are on Ondra's card.
static func unmarked(s: UiState) -> Array:
	return s.sites.filter(func(p: Dictionary) -> bool: return id_of(str(p["name"])) == "" and not PLACES.has(p["at"]))


static func is_here(s: UiState, id: String) -> bool:
	return (s.landing.get("state", "") == "landed" or s.place == "Vantry") and s.here == "oru" if id == "vantry" else id == s.here


## Whether the course set goes there. Oru has one port, so a course to one is a course to the other.
static func is_course(s: UiState, id: String) -> bool:
	return s.route != "" and (id == s.route or id in ["oru", "vantry"] and s.route in ["oru", "vantry"])


## Where the job goes, when that is somewhere else than the place looked at, or "".
static func job_elsewhere(s: UiState, id: String, body := -1) -> String:
	var to := s.job_to
	if to.is_empty() or (body >= 0 and body == to.get("body")) or (body < 0 and id == mark_of(to)) or (id == "oru" and mark_of(to) == "vantry"):
		return ""
	return str(to["name"])


const LANES := [["ostrell", "oru", -0.02], ["sill", "hale", 0.05], ["corrin", "hale", -0.05], ["hale", "harrow", -0.02]]

const BODY_SHADER := "shader_type canvas_item;
uniform vec3 base; uniform vec3 other; uniform vec3 cap; uniform vec2 sun; uniform float seed;
float h(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7))+seed)*43758.5);}
float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.0-2.0*f);
 return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
void fragment(){vec2 p=(UV*2.0-1.0)*1.05;float r=length(p);float w=fwidth(r);
 float z=sqrt(max(0.0,1.0-r*r));vec3 nn=vec3(p,z);
 vec2 q=vec2(atan(p.x,z+0.001),asin(clamp(p.y,-1.0,1.0)))*3.0;
 float t=n(q*1.3)*0.5+n(q*3.1)*0.3+n(q*8.0)*0.2;
 vec3 c=mix(other,base,smoothstep(0.3,0.65,t));c=mix(c,cap,smoothstep(0.72,0.86,p.y+t*0.12));
 float l=max(0.0,dot(nn,normalize(vec3(sun,0.42))));
 COLOR=vec4(c*(l*1.15+0.02),1.0-smoothstep(1.0-w,1.0,r));}"

const ONDRA_SHADER := "shader_type canvas_item;
uniform float planet; // planet radius as a share of half the rect
float h(float x){return fract(sin(x*91.17)*43758.5);}
float n1(float x){float i=floor(x),f=fract(x);f=f*f*(3.0-2.0*f);return mix(h(i),h(i+1.0),f);}
float h2(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5);}
float n2(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.0-2.0*f);
 return mix(mix(h2(i),h2(i+vec2(1,0)),f.x),mix(h2(i+vec2(0,1)),h2(i+vec2(1,1)),f.x),f.y);}
void fragment(){
 vec2 p=(UV*2.0-1.0)/planet; float a=0.14; p=mat2(vec2(cos(a),sin(a)),vec2(-sin(a),cos(a)))*p;
 vec2 e=vec2(p.x,p.y/0.35); float d=length(e); float dw=fwidth(d);
 float ring=smoothstep(1.42-dw,1.42,d)*(1.0-smoothstep(2.78-dw,2.78,d));
 float dens=0.35+0.65*n1(d*22.0); dens*=0.75+0.25*n1(d*70.0);
 dens*=1.0-0.85*smoothstep(2.27,2.30,d)*(1.0-smoothstep(2.37,2.40,d));
 dens*=mix(0.35,1.0,smoothstep(1.42,1.75,d));
 vec3 rc=vec3(0.70,0.64,0.56)*(0.42+0.66*dens);
 // Shadow of the planet falls away from the star, to the right.
 vec2 s=vec2(p.x*0.93+p.y*0.9,p.y*2.1-p.x*0.35);
 float sh=smoothstep(0.86,1.02,abs(s.y))+(1.0-step(0.0,p.x)); rc*=mix(0.04,1.0,clamp(sh,0.0,1.0));
 float r=length(p); float rw=fwidth(r); float ball=1.0-smoothstep(1.0-rw,1.0,r);
 float z=sqrt(max(0.0,1.0-r*r)); vec3 nn=vec3(p,z);
 float lat=p.y+0.30*z*0.35; float wob=n2(vec2(atan(p.x,z+.001)*5.0,lat*16.0))*0.05;
 float b=n1((lat+wob)*11.0)*0.6+n1((lat+wob)*31.0)*0.4;
 vec3 pc=mix(vec3(0.58,0.43,0.30),vec3(0.86,0.75,0.60),smoothstep(0.25,0.75,b));
 float l=max(0.0,dot(nn,normalize(vec3(-0.72,-0.30,0.55))));
 float rs=smoothstep(0.16,0.20,p.y+p.x*0.02)*(1.0-smoothstep(0.30,0.34,p.y)); 
 pc*=l*1.15*(1.0-0.35*rs)+0.012;
 float front=step(0.0,p.y);
 vec4 col=vec4(pc,ball); float ra=ring*mix(0.55,0.97,dens);
 vec3 mixc; float al;
 if(front>0.5){al=ra+ball*(1.0-ra);mixc=(rc*ra+pc*ball*(1.0-ra))/max(al,0.001);}
 else{al=ball+ra*(1.0-ball);mixc=(pc*ball+rc*ra*(1.0-ball))/max(al,0.001);}
 COLOR=vec4(mixc,al);}"

const STAR_SHADER := "shader_type canvas_item; render_mode blend_add;
void fragment(){float r=length(UV*2.0-1.0)*10.0; float c=1.0-smoothstep(0.93,1.05,r);
 float g=0.55*exp(-max(r-1.0,0.0)*0.75)+0.16*max(0.0,1.0-r/10.0);
 COLOR=vec4(mix(vec3(0.80,0.68,0.52),vec3(1.0,0.97,0.90),c),max(c,g*(1.0-smoothstep(7.0,10.0,r))));}"

var state: UiState
var compact := false ## the wrist: names only
## With large text the place card is wide, so the chart keeps to this many pixels. 0 is all.
var keep := 0.0:
	set(v):
		if v != keep:
			keep = v
			_place_bodies()
## Areas labels stay out of: the title, the legend and the card.
var avoid: Array[Rect2] = []:
	set(v):
		if v != avoid:
			avoid = v
			if _front != null:
				_front.queue_redraw()
var current := "oru"

var _back: Control
var _front: Control
var _bodies := {} # id -> ColorRect
var _hover := ""


static func make(s: UiState, small := false) -> UiMapView:
	var v := UiMapView.new()
	v.state = s
	v.compact = small
	if PLACES.has(s.route):
		v.current = s.route
	elif PLACES.has(mark_of(s.job_to)) and not is_here(s, mark_of(s.job_to)):
		v.current = mark_of(s.job_to)
	elif PLACES.has(s.here):
		v.current = s.here
	return v


func _ready() -> void:
	focus_mode = Control.FOCUS_ALL
	clip_contents = true
	_back = _layer(_draw_back)
	_body("star", STAR_SHADER, {})
	_body("ondra", ONDRA_SHADER, {"planet": 1.0 / 2.95})
	_body("oru", BODY_SHADER, {"base": Vector3(0.68, 0.38, 0.23), "other": Vector3(0.42, 0.22, 0.13), "cap": Vector3(0.75, 0.66, 0.58), "seed": 1.0})
	_body("sill", BODY_SHADER, {"base": Vector3(0.80, 0.83, 0.85), "other": Vector3(0.50, 0.56, 0.60), "cap": Vector3(0.95, 0.96, 0.97), "seed": 5.0})
	_body("hale", BODY_SHADER, {"base": Vector3(0.45, 0.42, 0.39), "other": Vector3(0.27, 0.25, 0.23), "cap": Vector3(0.42, 0.40, 0.38), "seed": 9.0})
	_front = _layer(_draw_front)
	resized.connect(_place_bodies)
	focus_entered.connect(_front.queue_redraw)
	focus_exited.connect(_front.queue_redraw)
	state.changed.connect(_on_changed)
	UiSettings.shared().changed.connect(_on_setting)
	_place_bodies()


func _on_changed(part: String) -> void:
	if part == "places":
		_front.queue_redraw()


func _on_setting(_k: String) -> void:
	_front.queue_redraw()


func _layer(draw_it: Callable) -> Control:
	var c := Control.new()
	c.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	c.draw.connect(draw_it)
	add_child(c)
	return c


func _body(id: String, code: String, values: Dictionary) -> void:
	var r := ColorRect.new()
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var m := ShaderMaterial.new()
	m.shader = Shader.new()
	m.shader.code = code
	for k in values:
		m.set_shader_parameter(k, values[k])
	if values.has("base"):
		m.set_shader_parameter("sun", (STAR - (PLACES[id][2] as Vector2)).normalized())
	r.material = m
	_bodies[id] = r
	add_child(r)


## The chart's own size: without the empty strip behind the card when that strip is not drawn.
func _chart() -> Vector2:
	return DESIGN if keep <= 0.0 else Vector2(1150, DESIGN.y)


func _area() -> Vector2:
	return size if keep <= 0.0 else Vector2(keep, size.y)


## Chart units to pixels.
func factor() -> float:
	return minf(maxf(_area().x, 1.0) / _chart().x, maxf(_area().y, 1.0) / _chart().y)


func at(p: Vector2) -> Vector2:
	var f := factor()
	return p * f + (_area() - _chart() * f) * 0.5


func _place_bodies() -> void:
	if _back == null:
		return
	for id in _bodies:
		var c := STAR if id == "star" else (PLACES[id][2] as Vector2)
		var half := 210.0
		if id == "ondra": half = 74.0 * 2.95
		elif id != "star": half = PLACES[id][3] * 1.05
		half *= factor()
		_bodies[id].position = at(c) - Vector2(half, half)
		_bodies[id].size = Vector2(half, half) * 2.0
	_back.queue_redraw()
	_front.queue_redraw()


func select(id: String) -> void:
	if not PLACES.has(id) or id == current:
		return
	current = id
	_front.queue_redraw()
	selected.emit(id)


## The nearest place in a direction, or "" when there is none that way.
func toward(from: String, dir: Vector2) -> String:
	var best := ""
	var cost := INF
	for id in PLACES:
		if id == from:
			continue
		var d: Vector2 = PLACES[id][2] - PLACES[from][2]
		var along := d.normalized().dot(dir)
		if along < 0.38:
			continue
		var c := d.length() / (along * along)
		if c < cost:
			cost = c
			best = id
	return best


func under(p: Vector2) -> String:
	var best := ""
	var near := 30.0
	# A city on its moon, before the moon round it.
	if at(PLACES["vantry"][2]).distance_to(p) < 14.0:
		return "vantry"
	for id in PLACES:
		var d: float = at(PLACES[id][2]).distance_to(p) - PLACES[id][3] * factor()
		if d < near:
			near = d
			best = id
	return best


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseMotion:
		var h := under(e.position)
		if h != _hover:
			_hover = h
			mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND if h != "" else Control.CURSOR_ARROW
			_front.queue_redraw()
	elif e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT:
		var hit := under(e.position)
		if hit != "":
			select(hit)
			if e.double_click:
				accepted.emit(hit)
	elif e.is_action_pressed("ui_accept"):
		accepted.emit(current)
		accept_event()
	else:
		for d in [["ui_left", Vector2.LEFT], ["ui_right", Vector2.RIGHT], ["ui_up", Vector2.UP], ["ui_down", Vector2.DOWN]]:
			if e.is_action_pressed(d[0], true):
				var next := toward(current, d[1])
				if next != "": # otherwise focus moves on to the next control
					select(next)
					accept_event()


func _draw_back() -> void:
	_back.draw_rect(Rect2(Vector2.ZERO, size), Color("020304"))
	var f := factor()
	var rng := RandomNumberGenerator.new()
	rng.seed = 117
	for i in 260:
		var b := rng.randf_range(0.12, 0.55)
		_back.draw_circle(Vector2(rng.randf() * size.x, rng.randf() * size.y), rng.randf_range(0.4, 1.1) * maxf(f, 0.6), Color(b, b, b))
	var hair := Color(0.72, 0.82, 0.84, 0.32)
	for o in [Vector2(247, 97), Vector2(351, 139), Vector2(456, 180)]:
		_back.draw_polyline(_ellipse(Vector2(592, 439), o, -0.03), hair, 1.0, true)
	_back.draw_polyline(_ellipse(Vector2(60, 220), Vector2(570, 270), 0.42), Color(hair, 0.24), 1.0, true)
	# Two stretches of the belt, close to the viewer.
	for stretch in [
			[Vector2(690, -20), Vector2(840, 80), Vector2(1010, 190), Vector2(1130, 420), 280, 26.0],
			[Vector2(1190, 520), Vector2(1180, 640), Vector2(1080, 730), Vector2(850, 840), 330, 48.0],
			[Vector2(-20, 660), Vector2(90, 690), Vector2(190, 740), Vector2(330, 840), 150, 30.0]]:
		for i in int(stretch[4] * (0.5 if compact else 1.0)):
			var p: Vector2 = (stretch[0] as Vector2).bezier_interpolate(stretch[1], stretch[2], stretch[3], rng.randf())
			p += Vector2(rng.randfn(), rng.randfn()) * float(stretch[5])
			_rock(at(p), maxf(0.8, pow(rng.randf(), 4.0) * 7.0 + 1.1) * f, rng)


func _rock(c: Vector2, r: float, rng: RandomNumberGenerator) -> void:
	var pts := PackedVector2Array()
	var lit := PackedVector2Array()
	var turn := rng.randf() * TAU
	for i in 7:
		var v := Vector2.from_angle(turn + i * TAU / 7.0) * r * rng.randf_range(0.7, 1.1)
		pts.append(c + v)
		lit.append(c + v * 0.68 + Vector2(-0.26, -0.18) * r)
	var tint := rng.randf_range(0.65, 1.0)
	_back.draw_colored_polygon(pts, Color(0.20, 0.17, 0.14) * tint)
	if r > 1.2:
		_back.draw_colored_polygon(lit, Color(0.46, 0.41, 0.36) * tint)


func _ellipse(c: Vector2, r: Vector2, turn: float) -> PackedVector2Array:
	var out := PackedVector2Array()
	for i in 129:
		var a := TAU * i / 128.0
		out.append(at(c + Vector2(cos(a) * r.x, sin(a) * r.y).rotated(turn)))
	return out


func _curve(a: Vector2, b: Vector2, bend: float) -> PackedVector2Array:
	var mid := (a + b) * 0.5 + (b - a).orthogonal() * bend * 2.0
	var out := PackedVector2Array()
	for i in 33:
		var t := i / 32.0
		out.append(at(a.lerp(mid, t).lerp(mid.lerp(b, t), t)))
	return out


static func dashes(on: CanvasItem, pts: PackedVector2Array, dash: float, gap: float, c: Color, w: float) -> void:
	var run := 0.0
	for i in pts.size() - 1:
		var a := pts[i]
		var left := a.distance_to(pts[i + 1])
		var dir := a.direction_to(pts[i + 1])
		while left > 0.001:
			var phase := fposmod(run, dash + gap)
			var step := minf(left, (dash if phase < dash else dash + gap) - phase)
			step = maxf(step, 0.05)
			if phase < dash:
				on.draw_line(a, a + dir * step, c, w, true)
			a += dir * step
			run += step
			left -= step


func _draw_front() -> void:
	for l in LANES:
		dashes(_front, _curve(PLACES[l[0]][2], PLACES[l[1]][2], l[2]), 7, 5, Color("8fb0b0"), 1.5)
	for r in state.raiders:
		if r is Array and r.size() == 2 and PLACES.has(r[0]) and PLACES.has(r[1]):
			dashes(_front, _curve(PLACES[r[0]][2], PLACES[r[1]][2], 0.04), 2, 5, UiStyle.danger(), 2.5)
	if PLACES.has(state.route) and PLACES.has(state.here) and state.route != state.here:
		_front.draw_polyline(_curve(PLACES[state.route][2], PLACES[state.here][2], -0.09), UiStyle.TEXT, 3.0, true)
	if not compact and keep <= 0.0:
		var px := UiStyle.px(UiStyle.SIZE_ROW)
		var p := at(STAR + Vector2(35, 5))
		_text(UiStyle.font(true), p, "Tamber", HORIZONTAL_ALIGNMENT_LEFT, 400, px, UiStyle.TEXT)
		_text(UiStyle.font(), p + Vector2(0, UiStyle.font().get_height(UiStyle.px(UiStyle.SIZE_BODY))), "The star", HORIZONTAL_ALIGNMENT_LEFT, 400, UiStyle.px(UiStyle.SIZE_BODY), UiStyle.SECONDARY)
	for id in PLACES:
		_draw_mark(id)
	_draw_labels()


func _draw_mark(id: String) -> void:
	var c := at(PLACES[id][2])
	var r: float = PLACES[id][3] * factor()
	var live: Dictionary = state.places.get(id, {})
	if id == "corrin":
		# The wheel, small.
		var pts := PackedVector2Array()
		for i in 33:
			pts.append(c + (Vector2.from_angle(TAU * i / 32.0) * Vector2(18, 7)).rotated(-0.2) * maxf(factor(), 0.6))
		_front.draw_polyline(pts, UiStyle.TEXT, 3.0, true)
		_front.draw_line(c + Vector2(-3, -11), c + Vector2(3, 11), UiStyle.TEXT, 1.5, true)
	elif r == 0.0:
		var s := 7.0
		var d := PackedVector2Array([c + Vector2(0, -s), c + Vector2(s, 0), c + Vector2(0, s), c + Vector2(-s, 0)])
		_front.draw_colored_polygon(d, Color("020304"))
		d.append(d[0])
		_front.draw_polyline(d, UiStyle.TEXT if is_open(state, id) else UiStyle.LINE, 2.0, true)
	if str(live.get("weather_tone", "")) != "" and id != "ondra":
		var ring := PackedVector2Array()
		for i in 65:
			ring.append(c + Vector2.from_angle(TAU * i / 64.0) * (r + 13.0 * maxf(factor(), 0.6)))
		dashes(_front, ring, 2, 4, UiStyle.attention(), 1.5)
	if id == mark_of(state.job_to):
		UiHudDraw.goal(_front, c, 9.0, UiStyle.good())
	if id == state.here:
		_corners(c, maxf(26.0 * factor(), r + 8), UiStyle.TEXT, 2.0)
	if id == current:
		var reach := maxf(r + 7.0, 15.0) if id != state.here else maxf(26.0 * factor(), r + 8) + 7.0
		_front.draw_arc(c, reach, 0, TAU, 64, UiStyle.FILL, 3.0 if has_focus() else 1.5, true)
	elif id == _hover:
		_front.draw_arc(c, maxf(r + 7.0, 15.0), 0, TAU, 48, UiStyle.LINE, 1.5, true)


func _corners(c: Vector2, h: float, col: Color, w: float) -> void:
	for s in [Vector2(-1, -1), Vector2(1, -1), Vector2(1, 1), Vector2(-1, 1)]:
		var p: Vector2 = c + s * h
		_front.draw_line(p, p - Vector2(s.x * 8, 0), col, w)
		_front.draw_line(p, p - Vector2(0, s.y * 8), col, w)


## Second line under a name, and its tone.
func line_for(id: String) -> Array:
	var live: Dictionary = state.places.get(id, {})
	if is_here(state, id):
		return ["You are here", ""]
	if id == mark_of(state.job_to):
		return ["Your job goes here", "good"]
	if not is_open(state, id):
		return ["Not open yet", "quiet"]
	if str(live.get("weather_tone", "")) != "":
		return [str(live.get("weather", "")), str(live["weather_tone"])]
	if id == "ondra":
		var more := unmarked(state).size()
		return ["Gas giant" + (", with %s near it" % UiWords.crates(more, "small station") if more > 0 else ", fuel in the clouds"), "quiet"]
	return [PLACES[id][1], "attention" if id == "grindstone" else "quiet"]


## Works out label places so that large text drops second lines before it overlaps.
func labels() -> Array:
	var out := []
	var taken: Array[Rect2] = []
	var f := factor()
	var edge := 4.0 if compact else 16.0
	var big := UiStyle.px(UiStyle.SIZE_ROW)
	var small := UiStyle.px(UiStyle.SIZE_BODY)
	var marks: Array[Rect2] = avoid.duplicate()
	for id in PLACES:
		var r := maxf(PLACES[id][3] * f * 0.8, 8.0)
		marks.append(Rect2(at(PLACES[id][2]) - Vector2(r, r), Vector2(r, r) * 2))
	var order := PLACES.keys()
	order.erase(current)
	order.push_front(current)
	var job := mark_of(state.job_to)
	if job != current and PLACES.has(job):
		order.erase(job)
		order.insert(1, job)
	if state.here != current and PLACES.has(state.here):
		order.erase(state.here)
		order.insert(1, state.here)
	for id in order:
		var nw := UiStyle.font(true).get_string_size(PLACES[id][0], HORIZONTAL_ALIGNMENT_LEFT, -1, big)
		var second := line_for(id)
		var sw := UiStyle.font().get_string_size(second[0], HORIZONTAL_ALIGNMENT_LEFT, -1, small)
		var c := at(PLACES[id][2])
		var off: Vector2 = PLACES[id][4] * f
		var gap := maxf(PLACES[id][3] * f, 8.0) + 8.0
		# The drawn position first, then right, left, below and above the mark.
		var tries := [[off, PLACES[id][5]], [Vector2(gap, 0), "r"], [Vector2(-gap, 0), "l"], [Vector2(0, gap + nw.y * 0.5), "c"], [Vector2(0, -gap - nw.y * 0.5), "c"]]
		var done := false
		for with_second in ([true, false] if not compact else [false]):
			for t in tries:
				var w := maxf(nw.x, sw.x if with_second else 0.0)
				var x: float = c.x + t[0].x - (w if t[1] == "l" else (w * 0.5 if t[1] == "c" else 0.0))
				var box := Rect2(x, c.y + t[0].y - nw.y * 0.5, w, nw.y + (sw.y if with_second else 0.0))
				box.position.x = clampf(box.position.x, edge, maxf(edge, _area().x - w - edge))
				box.position.y = clampf(box.position.y, 4.0, maxf(4.0, size.y - box.size.y - 4.0))
				var clear := true
				for o in taken + marks:
					if o.grow(1).intersects(box):
						clear = false
						break
				if clear:
					taken.append(box)
					out.append({"id": id, "box": box, "side": t[1], "second": second if with_second else []})
					done = true
					break
			if done:
				break
	return out


func _draw_labels() -> void:
	var big := UiStyle.px(UiStyle.SIZE_ROW)
	var small := UiStyle.px(UiStyle.SIZE_BODY)
	for l in labels():
		var ink := UiStyle.TEXT if is_open(state, l["id"]) else UiStyle.SECONDARY
		var box: Rect2 = l["box"]
		var centre := HORIZONTAL_ALIGNMENT_CENTER if l["side"] == "c" else HORIZONTAL_ALIGNMENT_LEFT
		var y := box.position.y + UiStyle.font(true).get_ascent(big)
		_text(UiStyle.font(true), Vector2(box.position.x, y), PLACES[l["id"]][0], centre, box.size.x, big, ink)
		if not l["second"].is_empty():
			y = box.position.y + UiStyle.font(true).get_height(big) + UiStyle.font().get_ascent(small)
			_text(UiStyle.font(), Vector2(box.position.x, y), l["second"][0], centre, box.size.x, small, UiStyle.tone(l["second"][1]))


func _text(font: Font, p: Vector2, s: String, align: HorizontalAlignment, w: float, px: int, c: Color) -> void:
	_front.draw_string_outline(font, p, s, align, w + 1, px, 5, Color(0, 0, 0, 0.65))
	_front.draw_string(font, p, s, align, w + 1, px, c)
