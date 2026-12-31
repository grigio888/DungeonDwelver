#!/bin/bash
# show_moves.sh file.blend out.jpg columns [--install] "Idle:fl,side" "Walk:front@1+9+17" ...
A=/var/home/ps5/Desktop/testing/art-source; H=$A/tripo/preview/_anim; echo 900 > /proc/self/oom_score_adj
F=$1; OUT=$2; C=$3; shift 3
timeout 280 flatpak run org.blender.Blender -b --factory-startup $F --python $A/mage_anim/show_moves.py -- $H "$@" 2>&1 | grep -E "^INST|^SHOWN|Error|line [0-9]"
L=""; for x in "$@"; do case $x in --*) continue;; esac; m=${x%%:*}; v=${x##*:}; w=${v%%@*}; for q in ${w//,/ }; do for k in $(seq 0 31); do [ -f $H/${m}_${k}_$q.png ] && L="$L $H/${m}_${k}_$q.png"; done; done; done
magick montage $L -tile ${C}x -geometry ${SIZE:-240x240}+1+1 -alpha off -quality 90 $H/$OUT; rm -f $L
