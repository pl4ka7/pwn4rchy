#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set to the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set to the Pwn4rchy development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-app-grid-keyboard
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn4rchy-development.tar.gz"
ssh_guest 'set -eu; mkdir -p /tmp/pwn-check; tar -xzf /tmp/pwn4rchy-development.tar.gz -C /tmp/pwn-check; cd /tmp/pwn-check/pwn4rchy; ./install.sh --desktop-only >/tmp/pwn-install.log; export LANG=C.UTF-8 OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); omarchy theme set pwn4rchy; omarchy menu refresh'
press meta_l-alt-spc
sleep 3
capture_console 'grid-shortcut'
tesseract "$RUN_DIR/grid-shortcut.png" stdout --psm 11 2>/dev/null > "$RUN_DIR/grid-ocr.txt"
if ! grep -qi 'search apps' "$RUN_DIR/grid-ocr.txt"; then cat "$RUN_DIR/grid-ocr.txt"; echo GRID_SHORTCUT_NOT_OBSERVED; exit 1; fi
echo GRID_SHORTCUT_OK
type_text foot
sleep 2
capture_console 'grid-search-foot'
tesseract "$RUN_DIR/grid-search-foot.png" stdout --psm 11 2>/dev/null > "$RUN_DIR/search-ocr.txt"
if ! grep -qi 'foot' "$RUN_DIR/search-ocr.txt"; then cat "$RUN_DIR/search-ocr.txt"; echo GRID_SEARCH_NOT_OBSERVED; exit 1; fi
echo GRID_SEARCH_FOOT_OK
press ret
sleep 5
ssh_guest 'set -eu; export XDG_RUNTIME_DIR=/run/user/$(id -u); export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); hyprctl clients -j | jq -e "any(.[]; (.class | ascii_downcase) == \"foot\")"' >/dev/null
capture_console 'grid-foot-launched'
echo GRID_FOOT_LAUNCH_OK
