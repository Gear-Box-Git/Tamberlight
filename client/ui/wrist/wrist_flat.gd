class_name UiWristFlat
extends UiScreen
## The wrist device drawn flat over the world, for use until the arm model carries the slate.

signal course_chosen(place: String)

var apps: UiWristApps
var start_app := "Jobs"


func _init() -> void:
	cover = 0.45


func build() -> void:
	var mid := CenterContainer.new()
	mid.mouse_filter = Control.MOUSE_FILTER_IGNORE
	body.add_child(mid)
	var frame := PanelContainer.new()
	var s := UiStyle.box(Color("33383a"), Color("9a9da0"), 0, 12)
	s.border_width_left = 5
	s.border_width_right = 5
	s.set_corner_radius_all(6)
	s.anti_aliasing = true
	frame.add_theme_stylebox_override("panel", s)
	mid.add_child(frame)
	apps = UiWristApps.make(state, link)
	apps.app = start_app
	apps.course_chosen.connect(func(id: String) -> void: course_chosen.emit(id))
	apps.go.connect(func(to: String) -> void: go.emit(to))
	frame.add_child(apps)
	hint("wrist", "Put away")
	show_hints([["Q / E", "LB / RB", "Change page"]])


func open_app(name: String) -> void:
	start_app = name
	if apps != null:
		apps.open_app(name)


func first_focus() -> void:
	apps.open_app(apps.app)


func back() -> bool:
	return apps.back()
