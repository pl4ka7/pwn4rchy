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
for item in interfaces identity; do
  case $item in
    interfaces) category=network; query='Network interfaces'; pattern='UNKNOWN|enpos3' ;;
    identity) category=identity; query='Current user and groups'; pattern='uid.*omarchy|omarchy.*gid' ;;
  esac
  ssh_guest "export OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/\$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=\$XDG_RUNTIME_DIR/bus; omarchy menu summon pwn4rchy.$category" >/dev/null
  sleep 2
  type_text "$query"
  sleep 2
  capture_console "$item-search"
  tesseract "$RUN_DIR/$item-search.png" stdout --psm 11 2>/dev/null > "$RUN_DIR/$item-search-ocr.txt"
  if ! grep -qiE 'interfaces|current user' "$RUN_DIR/$item-search-ocr.txt"; then cat "$RUN_DIR/$item-search-ocr.txt"; echo "SEARCH_FAILED $item"; exit 1; fi
  press ret
  sleep 4
  capture_console "$item-launched"
  tesseract "$RUN_DIR/$item-launched.png" stdout --psm 11 2>/dev/null > "$RUN_DIR/$item-output-ocr.txt"
  if ! grep -qiE "$pattern" "$RUN_DIR/$item-output-ocr.txt"; then cat "$RUN_DIR/$item-output-ocr.txt"; echo "OUTPUT_NOT_CONFIRMED $item"; exit 1; fi
  echo "LAUNCH_OK $item"
  press ret
  sleep 2
done
