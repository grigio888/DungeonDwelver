extends Area3D
## Greybox stimulus trigger (CaveEntrance.gd pattern).
##
## Self-connects body_entered/body_exited in _ready and re-emits them as a
## single `stimulus` signal carrying the event type, the phase ("entered" or
## "exited") and the body, so the debug level can log every event in one
## place. Set `event_type` per instance (e.g. "cave_entrance", "lantern").
## The debug level maps these raw payload values to the unified stimulus
## taxonomy at display time ("cave_entrance" -> "trigger:cave_entrance",
## "lantern" -> "light:lantern"; see debug_level.gd::_taxonomy_label).
##
## DIVERGENCE from demo/src/CaveEntrance.gd (review item 11): that script
## filters `body.name == "Player"` before emitting. This trigger deliberately
## re-emits EVERY entering/exiting body — stubs, spy bodies and the enemy all
## fire — so the debug level can log and exercise the full wiring, not just
## player interactions. Production scenes should keep the Player filter.

signal stimulus(event_type: String, phase: String, body: Node3D)

@export var event_type: String = "generic"


func _ready() -> void:
	body_entered.connect(_on_body_entered)
	body_exited.connect(_on_body_exited)


func _on_body_entered(body: Node3D) -> void:
	stimulus.emit(event_type, "entered", body)


func _on_body_exited(body: Node3D) -> void:
	stimulus.emit(event_type, "exited", body)
