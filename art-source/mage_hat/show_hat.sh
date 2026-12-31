#!/bin/bash
# show_hat.sh copy.blend keys.npz|- out.jpg columns "Walk:w,ws@1+5+9" ... [--check] : put the hat on a copy, check it, take pictures
A=/var/home/ps5/Desktop/testing/art-source; F=$1; K=$2; OUT=$3; C=$4; shift 4; D=$(dirname $F); echo 900 > /proc/self/oom_score_adj
timeout 500 flatpak run org.blender.Blender -b --factory-startup $F --python $A/mage_hat/show_hat.py -- $K $D "$@" 2>&1 | grep -E "^TOUCH|Error|line [0-9]"
L=""; for x in "$@"; do case $x in --*) continue;; esac; m=${x%%:*}; v=${x##*:}; w=${v%%@*}; for q in ${w//,/ }; do for f in $D/${m}_[0-9][0-9]_$q.png; do L="$L $f"; done; done; done
[ -n "$L" ] && magick montage $L -tile ${C}x -geometry ${SIZE:-240x240}+1+1 -alpha off -quality 90 $D/$OUT && rm -f $L
