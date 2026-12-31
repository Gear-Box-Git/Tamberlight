## Before and after, one line for each number: what it was, what it becomes, and whether that is good.
class_name GearLines
extends VBoxContainer

## name: [how to write it, the top of its bar or 0 for no bar]
const FORMS := {
	"Weight": ["kg", 0.0], "Stops bullets": ["share", 0.6], "Stops rock": ["share", 0.8], "Hottest": ["degrees", 0.0], "Coldest": ["degrees", 0.0],
	"Running speed": ["share", 1.0], "Turning in flight": ["g", 0.0], "Climbing": ["share", 1.0], "Pack room": ["litres", 0.0],
	"Damage": ["plain", 120.0], "Kick": ["plain", 6.0], "Aim speed": ["seconds", 0.8], "Accuracy": ["cone", 12.0], "Noise": ["metres", 900.0],
	"Through armour": ["plain", 100.0],
}


## `lines` come from GearBook. `tops` replaces the top of a line's bar, such as the most a person can carry.
func fill(lines: Array, tops := {}) -> void:
	UiKit.clear(self)
	add_theme_constant_override("separation", 7)
	for l: Dictionary in lines:
		var form: Array = FORMS.get(l["name"], ["plain", 0.0])
		var gun_weight: bool = l["name"] == "Weight" and not tops.has("Weight")
		var how: String = "grams" if gun_weight else form[0]
		var row := UiKit.hbox(12)
		add_child(row)
		row.add_child(UiKit.label(l["name"]))
		row.add_child(UiKit.space())
		if l["better"] != null:
			var word := words(how, l["after"] - l["before"], true, l)
			if word != "":
				row.add_child(UiKit.label(("Better, " if l["better"] else "Worse, ") + word, "Body", "good" if l["better"] else "danger"))
		row.add_child(UiKit.label(words(how, l["after"]), "Strong"))
		var top: float = tops.get(l["name"], form[1])
		if gun_weight:
			top = 9000.0
		if top > 0:
			var bar := UiBar.make(0, true)
			bar.value = l["after"] / top
			if l["better"] != null:
				bar.mark = l["before"] / top
			add_child(bar)
		else:
			add_child(UiKit.line())


## A number as people say it. `change` writes a difference, with its sign. Empty when it is too small to show.
static func words(how: String, n: float, change := false, line := {}) -> String:
	var out := ""
	match how:
		"kg": out = _signed("%.1f", n, change) + " kg"
		"grams": out = _signed("%.2f", n / 1000.0, change) + " kg"
		"share": out = _signed("%.0f", n * 100.0, change) + "%"
		"degrees": out = _signed("%.0f", n, true if n < 0 else change) + " °C"
		"g": out = _signed("%.2f", n, true) + " g"
		"litres": out = _signed("%.0f", n, change) + " litres"
		"seconds": out = _signed("%.2f", n, change) + " s"
		"metres": out = _signed("%.0f", n, change) + " m"
		"cone":
			# Shown as the width of the cone at 100 m, because nobody thinks in one over degrees.
			if change:
				out = _signed("%.0f", (_wide(line["after"]) - _wide(line["before"])) * 100.0, true) + " cm at 100 m"
			else:
				out = "%.0f cm at 100 m" % (_wide(n) * 100.0)
		_: out = _signed("%.1f", n, change)
	if change and out.lstrip("+−").lstrip("0.").strip_edges() in ["", "%", "kg", "g", "°C", "s", "m", "litres", "cm at 100 m"]:
		return ""
	return out


static func _wide(accuracy: float) -> float:
	return 2.0 * 100.0 * tan(deg_to_rad(1.0 / accuracy))


static func _signed(form: String, n: float, change: bool) -> String:
	# Rounded here, because Windows and Linux write a half differently.
	var tens := pow(10.0, form[2].to_int())
	var body := form % (roundf(absf(n) * tens) / tens)
	var nothing := body.lstrip("0.") == ""
	if nothing or not change:
		return body if n >= 0 or nothing else "−" + body
	return ("+" if n > 0 else "−") + body
