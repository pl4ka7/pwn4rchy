#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_OLD_PACKAGE:?Set the earlier development archive}"
: "${PWN_PACKAGE:?Set the corrected development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-about-restore
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_OLD_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-old.tar.gz"
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-new.tar.gz"
ssh_guest 'set -eu; mkdir -p /tmp/old /tmp/new; tar -xzf /tmp/pwn-old.tar.gz -C /tmp/old; tar -xzf /tmp/pwn-new.tar.gz -C /tmp/new; cd /tmp/old/pwn4rchy; ./install.sh --desktop-only >/tmp/old-install.log; cd /tmp/new/pwn4rchy; ./install.sh --desktop-only >/tmp/new-install.log; export LANG=C.UTF-8 OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); omarchy theme set pwn4rchy; omarchy menu refresh; omarchy-shell notifications dismissAll' >/dev/null
press meta_l-spc
sleep 3
capture_console 'root-about-restored'
tesseract "$RUN_DIR/root-about-restored.png" stdout --psm 11 2>/dev/null > "$RUN_DIR/root-ocr.txt"
if ! grep -qi 'about' "$RUN_DIR/root-ocr.txt"; then cat "$RUN_DIR/root-ocr.txt"; echo ABOUT_ROOT_NOT_FOUND; exit 1; fi
echo NATIVE_ABOUT_VISIBLE
# Search in the root rather than depend on the position of other rows.
type_text 'about'
sleep 2
capture_console 'root-about-search'
press ret
sleep 5
ssh_guest 'export XDG_RUNTIME_DIR=/run/user/$(id -u); export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); hyprctl clients -j | jq -e "any(.[]; .mapped and .class == \"org.omarchy.about\")"' >/dev/null
capture_console 'native-about-open'
echo NATIVE_ABOUT_OPENED
press spc
sleep 2
press meta_l-spc
sleep 2
for i in $(seq 1 10); do press down; sleep 0.1; done
sleep 2
capture_console 'root-pwn-selected'
tesseract "$RUN_DIR/root-pwn-selected.png" stdout --psm 11 2>/dev/null > "$RUN_DIR/root-pwn-ocr.txt"
if ! grep -qi 'pwn4rchy' "$RUN_DIR/root-pwn-ocr.txt"; then cat "$RUN_DIR/root-pwn-ocr.txt"; echo ROOT_PWN_NOT_FOUND; exit 1; fi
press ret
sleep 2
capture_console 'pwn-submenu-from-root'
tesseract "$RUN_DIR/pwn-submenu-from-root.png" stdout --psm 11 2>/dev/null > "$RUN_DIR/pwn-submenu-ocr.txt"
if ! grep -qi 'System diagnostics' "$RUN_DIR/pwn-submenu-ocr.txt"; then cat "$RUN_DIR/pwn-submenu-ocr.txt"; echo ROOT_PWN_OPEN_FAILED; exit 1; fi
echo PWN_MENU_KEYBOARD_NAV_OK
type_text 'about pwn4rchy'
sleep 2
capture_console 'pwn-about-search'
tesseract "$RUN_DIR/pwn-about-search.png" stdout --psm 11 2>/dev/null > "$RUN_DIR/pwn-ocr.txt"
if ! grep -qi 'about' "$RUN_DIR/pwn-ocr.txt"; then cat "$RUN_DIR/pwn-ocr.txt"; echo PWN_ABOUT_NOT_FOUND; exit 1; fi
press ret
sleep 5
ssh_guest 'export XDG_RUNTIME_DIR=/run/user/$(id -u); export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); hyprctl clients -j | jq -e "any(.[]; .mapped and .class == \"org.omarchy.about\")"' >/dev/null
capture_console 'pwn-about-open'
echo PWN_ABOUT_OPENED
