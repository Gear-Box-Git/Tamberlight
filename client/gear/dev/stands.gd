## Development only: answers what GunSling and PackStow ask of a person, for a bare model.
extends Node3D


func get_stance() -> int:
	return 0


func get_skeleton() -> Skeleton3D:
	return find_children("*", "Skeleton3D", true, false)[0]
