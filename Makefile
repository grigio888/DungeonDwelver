# List scene names, or debug one in a real window with verbose engine output:
#   make debug-scene                        list scene names
#   make debug-scene scene=cave_level       run scenes/cave_level.tscn
GODOT ?= /var/home/ps5/.local/bin/godot

.PHONY: debug cave debug-scene

debug:
	$(GODOT) --path /var/home/ps5/Desktop/testing res://scenes/debug_level.tscn

cave:
	$(GODOT) --path /var/home/ps5/Desktop/testing res://scenes/cave_level.tscn

debug-scene:
ifdef scene
	$(GODOT) --verbose --path /var/home/ps5/Desktop/testing "res://scenes/$(scene).tscn"
else
	@find scenes -name '*.tscn' -exec basename {} .tscn \; | sort
endif
