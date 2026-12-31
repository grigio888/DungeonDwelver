#!/bin/bash
# show_staff.sh out.jpg columns "Walk:w,ws@1+5+9" ... [--check] : solve, put on a copy, take pictures
A=/var/home/ps5/Desktop/testing/art-source; D=$A/tripo/preview/_staffmoves; echo 900 > /proc/self/oom_score_adj
OUT=$1; C=$2; shift 2; M=""; for x in "$@"; do case $x in --*) ;; *) M="$M ${x%%:*}";; esac; done
timeout 300 flatpak run org.blender.Blender -b --factory-startup $D/now.blend --python $A/mage_anim/staff_moves.py -- $D/keys.npz $M 2>&1 | grep -E "^MOVE|^   |Error|line [0-9]"
timeout 400 flatpak run org.blender.Blender -b --factory-startup $D/now.blend --python $A/mage_anim/show_staff.py -- $D/keys.npz $D "$@" 2>&1 | grep -E "^TOUCH|^PUT|Error|line [0-9]"
L=""; for x in "$@"; do case $x in --*) continue;; esac; m=${x%%:*}; v=${x##*:}; w=${v%%@*}; for q in ${w//,/ }; do for f in $D/${m}_[0-9][0-9]_$q.png; do L="$L $f"; done; done; done
magick montage $L -tile ${C}x -geometry ${SIZE:-240x240}+1+1 -alpha off -quality 90 $D/$OUT; rm -f $L
