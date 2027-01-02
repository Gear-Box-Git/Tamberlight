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

## Name, bar and figures side by side, where there is width for it and more height is wanted.
var across := false


## `lines` come from GearBook. `tops` replaces the top of a line's bar, such as the most a person can carry.
func fill(lines: Array, tops := {}) -> void:
	UiKit.clear(self)
	add_theme_constant_override("separation", 7)
	# Once something is being compared, every bar carries the mark of how it was.
	var compared := lines.any(func(l: Dictionary) -> bool: return l["better"] != null)
	# Large text puts what changed on a line of its own.
	var large := UiStyle.px(UiStyle.SIZE_BODY) > UiStyle.SIZE_BODY * 1.3
	var wide := across and not large
	for l: Dictionary in lines:
		var form: Array = FORMS.get(l["name"], ["plain", 0.0])
		var gun_weight: bool = l["name"] == "Weight" and not tops.has("Weight")
		var how: String = "grams" if gun_weight else form[0]
		var row := UiKit.hbox(12)
		add_child(row)
		var name := UiKit.label(l["name"])
		row.add_child(name)
		var gap := UiKit.space()
		row.add_child(gap)
		var said: Label = null
		if l["better"] != null:
			var word := change_words(how, l)
			if word != "":
				said = UiKit.label(word, "Body", "good" if l["better"] else "danger")
				if not large:
					row.add_child(said)
		row.add_child(UiKit.label(words(how, l["after"]), "Strong"))
		if said != null and large:
			said.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
			add_child(said)
		var top: float = tops.get(l["name"], form[1])
		if gun_weight:
			top = 9000.0
		if top > 0:
			var bar := UiBar.make(0, true)
			bar.value = l["after"] / top
			if compared:
				bar.mark = l["before"] / top
			if l["better"] != null:
				bar.changed = UiStyle.good() if l["better"] else UiStyle.danger()
			if wide:
				bar.custom_minimum_size.x = 60
				bar.size_flags_horizontal = Control.SIZE_EXPAND_FILL
				gap.free()
				name.custom_minimum_size.x = UiStyle.px(UiStyle.SIZE_BODY) * 6
				row.add_child(bar)
				row.move_child(bar, 1)
			else:
				add_child(bar)
		else:
			add_child(UiKit.line())


## "Down 19%, better": which way it went, by how much and whether that is good, so that no colour is needed.
static func change_words(how: String, l: Dictionary) -> String:
	var word := words(how, l["after"] - l["before"], true, l)
	if word == "":
		return ""
	var up := word.begins_with("+")
	var amount := word.lstrip("+−").trim_suffix(" at 100 m")
	# A bare number means little, so it is said as a share of what it was.
	if how == "plain" and l["before"] != 0.0:
		var share := roundi(absf(l["after"] / l["before"] - 1.0) * 100.0)
		if share > 0:
			amount = "%d%%" % share
	return "%s %s, %s" % ["Up" if up else "Down", amount, "better" if l["better"] else "worse"]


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
