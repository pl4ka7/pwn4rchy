#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set to the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set to the Pwn4rchy development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-category-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn4rchy-development.tar.gz"
ssh_guest 'set -eu; mkdir -p /tmp/pwn-check; tar -xzf /tmp/pwn4rchy-development.tar.gz -C /tmp/pwn-check; cd /tmp/pwn-check/pwn4rchy; ./install.sh --desktop-only >/tmp/pwn-install.log; export LANG=C.UTF-8 OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); omarchy theme set pwn4rchy; omarchy menu refresh'
ssh_guest 'set -eu; export XDG_RUNTIME_DIR=/run/user/$(id -u); export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); hyprctl eval "hl.monitor({ output = \"Virtual-1\", mode = \"1024x768@60\", position = \"0x0\", scale = 1 })"; sleep 3; hyprctl monitors -j | jq -e "any(.[]; .name == \"Virtual-1\" and .width == 1024 and .height == 768 and .scale == 1)"' >/dev/null
ssh_guest 'export OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; omarchy menu summon pwn4rchy.training' >/dev/null
sleep 2
for i in $(seq 1 10); do press down; sleep 0.1; done
sleep 2
capture_console 'training-scrolled'
tesseract "$RUN_DIR/training-scrolled.png" stdout --psm 11 2>/dev/null > "$RUN_DIR/training-scrolled-ocr.txt"
if ! grep -qi 'honeypot' "$RUN_DIR/training-scrolled-ocr.txt"; then cat "$RUN_DIR/training-scrolled-ocr.txt"; echo LAB_BOTTOM_NOT_OBSERVED; exit 1; fi
echo LAB_BOTTOM_VISIBLE_OK
