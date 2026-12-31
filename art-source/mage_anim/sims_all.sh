#!/bin/bash
# simulate the named movements without pictures
A=/var/home/ps5/Desktop/testing/art-source; H=$A/tripo/preview/_anim; mkdir -p $H/sim; echo 900 > /proc/self/oom_score_adj
for m in "$@"; do timeout 240 flatpak run org.blender.Blender -b --factory-startup /var/home/ps5/female_mage_inspect/mage_robe_equipped_v15.blend --python $A/mage_anim/sim_take.py -- $m $H/sim 2>&1 | grep -E "^SIM|Error|line [0-9]"; done
