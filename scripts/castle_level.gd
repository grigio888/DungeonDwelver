extends "res://scripts/cave_level.gd"
## Root of the procedural castle: the cave level's controls, torch, camera, fog
## and loading screen around a castle. No decals or rocks, and no light the cave
## does not have.

const Castle := preload("res://scripts/dungeon/castle/castle_dungeon.gd")
const CastleCamera := preload("res://scripts/dungeon/castle/castle_camera.gd")

## A castle_visual_kit.gd script; empty shows the greybox.
@export var visual_kit: Script


func _noun() -> String:
	return "castle"


func _new_camera() -> Node:
	return CastleCamera.new()


func _create(p_on_stage: Callable) -> Dictionary:
	return Castle.create(self, seed, dungeon_type, difficulty, p_on_stage, visual_kit)


func _dress_level() -> void:
	builder.add_child(Fog.build(layout))
