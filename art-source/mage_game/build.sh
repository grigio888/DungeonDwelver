#!/bin/bash
# Rebuilds the mage for Godot from art-source/mage/mage.blend (which is not changed). About 10 minutes.
#   bash art-source/mage_game/build.sh
# Replaces mage.glb, mage_staff.glb, the pictures and mage_anim.json in assets/models/mage, scenes/mage.tscn, and
# mage_game.blend here. Materials, shader and import settings in assets/models/mage are kept.
set -e -o pipefail
cd "$(dirname "$0")/../.."
P=$PWD H=$P/art-source/mage_game O=$P/assets/models/mage
W=$(mktemp -d "$H/work_XXXX")                       # inside the project: Blender's flatpak cannot see /tmp
trap 'rm -rf "$W"' EXIT
blend() { flatpak run org.blender.Blender -b --factory-startup "$P/art-source/mage/mage.blend" --python-exit-code 1 --python "$H/$1" -- "${@:2}" 2>&1 | { grep -E "^(REC|LOW|TOTAL|BIND|MESH|EXPORT)|Error|line [0-9]" || true; }; }
for m in "Idle,Walk 6" "Jog,Attack 3" "Spell,Hurt 5" "Death 4"; do blend record.py "$W" $m; done
blend build_low.py "$W"
blend bind.py "$W"
python3 "$H/fit.py" "$W"
blend assemble.py "$W" "$O"
cp "$H"/mage_{albedo,normal,orm}.png "$P"/art-source/mage_face/mage_{eyes,eyes_mask,iris,brows,mouth}.png "$O/"
cp "$P/art-source/mage_staff/staff_color.png" "$O/mage_staff_albedo.png"
godot --headless --path "$P" --import 2>&1 | { grep -iE "error|warning" || true; }
godot --headless --path "$P" --script res://art-source/mage_game/make_scene.gd
