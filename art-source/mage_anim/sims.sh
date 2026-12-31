#!/bin/bash
# Simulate movements one after another and make one overview picture: sims.sh out.jpg "Idle:fl,side" "Death:low,fr" ...
A=/var/home/ps5/Desktop/testing/art-source; H=$A/tripo/preview/_anim; mkdir -p $H/sim; echo 900 > /proc/self/oom_score_adj
OUT=$1; shift; L=""
for x in "$@"; do m=${x%%:*}; v=${x##*:}
  timeout 240 flatpak run org.blender.Blender -b --factory-startup /var/home/ps5/female_mage_inspect/mage_robe_equipped_v15.blend --python $A/mage_anim/sim_take.py -- $m $H/sim $H 8 $v 2>&1 | grep -E "^SIM|Error|line [0-9]"
  for w in ${v//,/ }; do for k in 0 1 2 3 4 5 6 7; do L="$L $H/${m}_${k}_$w.png"; done; done
done
magick montage $L -tile 8x -geometry 240x240+1+1 -alpha off -quality 90 $H/$OUT && rm -f $L
