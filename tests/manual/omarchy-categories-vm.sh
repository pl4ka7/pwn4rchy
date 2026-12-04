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
categories=(recon network web vulnerability exploit-development reverse fuzzing forensics identity wireless crypto cloud ai privacy training stealth)
patterns=('recon|osint' 'network' 'web' 'vuln' 'exploit' 'reverse' 'fuzzing' 'malware|forensic' 'identity' 'wireless' 'crypto|password' 'cloud|container' 'ai security|mcp' 'privacy' 'ctf|labs|diagnostics' 'stealth|privacy')
for i in "${!categories[@]}"; do
  category=${categories[$i]}
  ssh_guest "set -eu; export LANG=C.UTF-8 OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/\$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=\$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=\$(ls \"\$XDG_RUNTIME_DIR/hypr\" | head -1); export WAYLAND_DISPLAY=\$(find \"\$XDG_RUNTIME_DIR\" -maxdepth 1 -type s -name 'wayland-[0-9]*' -printf '%f\\n' | head -1); omarchy menu summon pwn4rchy.$category" >/dev/null
  sleep 2
  capture_console "category-$category"
  tesseract "$RUN_DIR/category-$category.png" stdout --psm 11 2>/dev/null > "$RUN_DIR/ocr-$category.txt"
  if grep -qiE "${patterns[$i]}" "$RUN_DIR/ocr-$category.txt"; then
    printf 'CATEGORY_OK %s\n' "$category"
  else
    printf 'CATEGORY_NOT_CONFIRMED %s\n' "$category"
    cat "$RUN_DIR/ocr-$category.txt"
    exit 1
  fi
done

ssh_guest 'set -eu; export LANG=C.UTF-8 OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); omarchy menu summon pwn4rchy.identity' >/dev/null
sleep 2
type_text 'Show current Kerberos tickets'
sleep 3
capture_console 'full-name-search'
tesseract "$RUN_DIR/full-name-search.png" stdout --psm 11 2>/dev/null > "$RUN_DIR/ocr-full-name-search.txt"
if ! grep -qi 'Kerberos tickets' "$RUN_DIR/ocr-full-name-search.txt"; then cat "$RUN_DIR/ocr-full-name-search.txt"; echo FULL_NAME_SEARCH_NOT_CONFIRMED; exit 1; fi
echo FULL_NAME_SEARCH_OK
