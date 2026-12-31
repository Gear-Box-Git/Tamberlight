extends SceneTree
## Prints the licences of Godot and everything inside it. build.py puts them in the playable folder.

func _initialize() -> void:
	print("GODOT ENGINE\n\n", Engine.get_license_text())
	for part: Dictionary in Engine.get_copyright_info():
		print("\n", part["name"])
		for p: Dictionary in part["parts"]:
			print("  Copyright ", ", ".join(PackedStringArray(p["copyright"])), "\n  Licence: ", p["license"])
	var texts := Engine.get_license_info()
	for name: String in texts:
		print("\n\n", name, "\n\n", texts[name])
	print("END OF LICENCES")
	quit()
