#!/usr/bin/env bash
# PROTOTYPE. Release-export the benchmark from a throwaway copy of the project and run it
# natively on the host GPU. Nothing outside $WORK and ./results is written.
#   TEMPLATE=/path/linux_release.x86_64 ./run.sh export|bench [args]|capture
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$HERE/../.." && pwd)
WORK=${WORK:-/tmp/opencode/vat}; P=$WORK/proj; BIN=$WORK/build/vat_bench.x86_64
# X11 cookie: the inherited XAUTHORITY can be stale after a session restart.
if [[ ! -r ${XAUTHORITY:-} ]]; then export XAUTHORITY=$(ls -t "$XDG_RUNTIME_DIR"/xauth_* | head -1); fi
export DISPLAY=${DISPLAY:-:0} DISABLE_LSFG=1
GD=(flatpak run --filesystem="$WORK" org.godotengine.Godot)
case ${1:-} in
export)
  mkdir -p "$P/prototypes/vat_bench" "$P/assets/models" "$WORK/build"
  cp "$HERE"/*.gd "$HERE"/*.gdshader "$HERE"/*.tscn "$P/prototypes/vat_bench/"
  cp "$ROOT"/assets/models/{goblin,spider}{,_far}.glb{,.import} "$P/assets/models/"
  cp "$ROOT"/assets/models/{goblin,spider}_{albedo,normal,orm}.png{,.import} "$P/assets/models/"
  printf 'config_version=5\n\n[application]\nconfig/name="vat_bench"\nrun/main_scene="res://prototypes/vat_bench/vat_bench.tscn"\nconfig/features=PackedStringArray("4.7", "Forward Plus")\n\n[display]\nwindow/size/viewport_width=1280\nwindow/size/viewport_height=720\n' > "$P/project.godot"
  cat > "$P/export_presets.cfg" <<P
[preset.0]
name="Linux"
platform="Linux"
runnable=true
export_filter="all_resources"
export_path="$BIN"

[preset.0.options]
custom_template/release="$TEMPLATE"
binary_format/embed_pck=false
binary_format/architecture="x86_64"
texture_format/s3tc_bptc=true
P
  cp "$TEMPLATE" "$WORK/template.x86_64"; sed -i "s|custom_template/release=.*|custom_template/release=\"$WORK/template.x86_64\"|" "$P/export_presets.cfg"
  "${GD[@]}" --headless --path "$P" --import
  "${GD[@]}" --headless --path "$P" --export-release Linux "$BIN"
  ;;
bench)   shift; "$BIN" --display-driver x11 -- --mode=bench "$@" ;;
capture) shift; "$BIN" --display-driver x11 -- --mode=capture --out="$WORK/cap" "$@" ;;
*) echo "usage: $0 export|bench|capture" >&2; exit 2 ;;
esac
