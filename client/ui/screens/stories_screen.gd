class_name UiStoriesScreen
extends UiDealScreen
## The journal: stories begun, those still to find, and how the finished ones ended.

const GROUPS := [["on", "Going on"], ["new", "Not begun"], ["ended", "Finished"]]

var group := ""
var chosen := ""


func _init() -> void:
	verb = "Story"
	part_shown = "story"


func _all(which: String) -> Array:
	return state.story.get("stories", []).filter(func(s: Dictionary) -> bool: return s["state"] == which)


func _pick_group(g: String) -> void:
	group = g
	chosen = ""
	refresh()


func fill_lists() -> void:
	_title.text = "Stories"
	_sub.text = "The one you follow is on your screen as you play. The others wait"
	if group == "":
		group = "on" if not _all("on").is_empty() else "new"
	for g: Array in GROUPS:
		group_row(g[1], _all(g[0]).size(), g[0] == group, _pick_group.bind(g[0]))
	var rows := _all(group)
	if rows.is_empty():
		_rows.add_child(UiKit.wrapped({"on": "You are in no story yet. Look under Not begun.", "new": "You have begun every story there is.", "ended": "No story is over yet."}[group], "Quiet"))
	if not rows.any(func(s: Dictionary) -> bool: return s["id"] == chosen):
		var mine := rows.filter(func(s: Dictionary) -> bool: return s["id"] == state.story.get("following"))
		chosen = "" if rows.is_empty() else (rows if mine.is_empty() else mine)[0]["id"]
	for s: Dictionary in rows:
		var line: String = {"on": s["objective"], "new": "Begins with %s" % s["starts_with"], "ended": s["ending"]["title"] if s["ending"] != null else ""}[group]
		var facts := [["", "Following"]] if s["id"] == state.story.get("following") else []
		if _large() and not facts.is_empty(): # beside the title it leaves the title no room
			line = "Following. " + str(line)
			facts = []
		list_row(s["id"], s["title"], line, facts, s["id"] == chosen, func() -> void: chosen = s["id"])


func fill_detail() -> void:
	for s: Dictionary in state.story.get("stories", []):
		if s["id"] == chosen and s["state"] == group:
			_detail_of(s)


func _detail_of(s: Dictionary) -> void:
	_detail.add_child(UiKit.wrapped(s["title"], "Heading"))
	_detail.add_child(UiKit.wrapped(s["summary"]))
	match s["state"]:
		"new":
			_say("Where to begin", s["way"])
			var on: bool = state.story.get("seeking") == s["id"]
			foot_button("Stop showing the way" if on else "Show me the way to %s" % s["starts_with"], _seek.bind("" if on else s["id"]))
		"on":
			_say(s["chapter"], s["objective"])
			if s["ask"] != null:
				_say("They wait for your answer", s["ask"]["question"])
			else:
				_say("The way", s["way"])
			if s["id"] != state.story.get("following"):
				foot_button("Follow this story", func() -> void: ask({"type": "Follow", "story": s["id"]}))
			elif s["ask"] != null:
				foot_button("Answer", func() -> void: go.emit("talk"))
		"ended":
			_say(s["ending"]["title"], s["ending"]["text"])
	if s["notes"] != null and not s["notes"].is_empty():
		_say("What you found", "\n\n".join(PackedStringArray(s["notes"])))


func _say(head: String, words: String) -> void:
	_detail.add_child(UiKit.line())
	_detail.add_child(UiKit.wrapped(head, "Strong")) # a long chapter name must not widen the column
	_detail.add_child(UiKit.wrapped(words))


func _seek(id: String) -> void:
	if link.game != null and link.game.has_method("seek_story"):
		link.game.call("seek_story", id)
