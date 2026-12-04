#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set to the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set to the Pwn4rchy development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-keyboard-menu
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn4rchy-development.tar.gz"
ssh_guest 'set -eu; mkdir -p /tmp/pwn-check; tar -xzf /tmp/pwn4rchy-development.tar.gz -C /tmp/pwn-check; cd /tmp/pwn-check/pwn4rchy; ./install.sh --desktop-only >/tmp/pwn-install.log; export LANG=C.UTF-8 OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); omarchy theme set pwn4rchy; omarchy menu refresh'
press meta_l-spc
sleep 3
capture_console 'original-menu-shortcut'
ocr_screen > "$RUN_DIR/root-menu-ocr.txt"
if ! grep -qiE 'apps|system|setup|install' "$RUN_DIR/root-menu-ocr.txt"; then cat "$RUN_DIR/root-menu-ocr.txt"; echo ROOT_MENU_NOT_OBSERVED; exit 1; fi
echo NATIVE_KEYBOARD_MENU_OK
ssh_guest 'set -eu; export LANG=C.UTF-8 OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); omarchy menu summon pwn4rchy'
sleep 2
type_text 'system diagnostics'
sleep 3
capture_console 'pwn-menu-search'
ocr_screen > "$RUN_DIR/search-menu-ocr.txt"
if ! grep -qi 'diagnostic' "$RUN_DIR/search-menu-ocr.txt"; then cat "$RUN_DIR/search-menu-ocr.txt"; echo SEARCH_NOT_OBSERVED; exit 1; fi
echo PWN_MENU_SEARCH_OK
press ret
sleep 6
capture_console 'pwn-doctor-launched'
ocr_screen > "$RUN_DIR/doctor-ocr.txt"
if ! grep -qiE 'native menu|catalog|nvidia|hyprland|diagnostic|omarchy' "$RUN_DIR/doctor-ocr.txt"; then cat "$RUN_DIR/doctor-ocr.txt"; echo LAUNCH_NOT_OBSERVED; exit 1; fi
echo PWN_DOCTOR_LAUNCH_OK
