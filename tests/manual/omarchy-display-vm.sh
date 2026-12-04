#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set to the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set to the Pwn4rchy development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-layout-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn4rchy-development.tar.gz"
ssh_guest 'set -eu; mkdir -p /tmp/pwn-check; tar -xzf /tmp/pwn4rchy-development.tar.gz -C /tmp/pwn-check; cd /tmp/pwn-check/pwn4rchy; ./install.sh --desktop-only >/tmp/pwn-install.log; export LANG=C.UTF-8 OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); omarchy theme set pwn4rchy; omarchy menu refresh'
for mode in small large; do
  if [[ $mode == small ]]; then width=1024; height=768; scale=1; else width=1920; height=1080; scale=1.5; fi
  ssh_guest "set -eu; export LANG=C.UTF-8 OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/\$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=\$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=\$(ls \"\$XDG_RUNTIME_DIR/hypr\" | head -1); export WAYLAND_DISPLAY=\$(find \"\$XDG_RUNTIME_DIR\" -maxdepth 1 -type s -name 'wayland-[0-9]*' -printf '%f\\n' | head -1); hyprctl eval 'hl.monitor({ output = \"Virtual-1\", mode = \"${width}x${height}@60\", position = \"0x0\", scale = ${scale} })'; sleep 3; hyprctl monitors -j | jq -e 'any(.[]; .name == \"Virtual-1\" and .width == ${width} and .height == ${height} and .scale == ${scale})'; hyprctl -j configerrors; omarchy menu summon pwn4rchy.identity" >/dev/null
  sleep 4
  capture_console "identity-$mode"
  tesseract "$RUN_DIR/identity-$mode.png" stdout --psm 11 2>/dev/null > "$RUN_DIR/ocr-$mode.txt"
  if ! grep -qi 'Kerberos tickets' "$RUN_DIR/ocr-$mode.txt"; then cat "$RUN_DIR/ocr-$mode.txt"; echo "LAYOUT_NOT_CONFIRMED $mode"; exit 1; fi
  echo "LAYOUT_OK ${width}x${height} scale=${scale}"
done
