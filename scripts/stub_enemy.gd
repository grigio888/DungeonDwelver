extends Node3D
## Print-only archetype stub for the debug arena.
##
## No movement, no perception, no state machine — it exists to verify spawn
## markers, colours and the sense-hint contract from the GDD (D-004):
## spider hunts by sound, dog by sound + light, goblin by light.
## The debug level builds the mesh + colour and assigns this script.
##
## DELIBERATE omission (review item n3): stubs have NO CollisionShape3D.
## They are visual markers only; a collider would put physical bodies inside
## trigger areas (the GoblinSpawn marker sits inside the CaveEntrance area)
## and emit stimulus events that muddy the signal the level is meant to
## observe. The real demo/components/Enemy.tscn owns the navigation capsule.

@export var archetype: String = "unknown"
@export var sense_hint: String = "none"


func _ready() -> void:
	print("[stub] spawned: %s | senses: %s | position: %s" % [archetype, sense_hint, global_position])


func despawn_log() -> void:
	print("[stub] despawned: %s" % archetype)
