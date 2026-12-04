#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the candidate development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-comparison-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn.tar.gz"
ssh_guest 'set -eu; mkdir -p /tmp/pwn-check; tar -xzf /tmp/pwn.tar.gz -C /tmp/pwn-check'
for stage in stock pwn; do
  if [[ $stage == pwn ]]; then
    ssh_guest 'set -eu; cd /tmp/pwn-check/pwn4rchy; ./install.sh --desktop-only >/tmp/pwn-install.log; export OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); omarchy theme set pwn4rchy; test "$(omarchy theme current)" = Pwn4rchy; omarchy menu refresh' >/dev/null
  else
    ssh_guest 'export OMARCHY_PATH=/usr/share/omarchy; test "$(omarchy theme current)" = "Tokyo Night"'
  fi
  if [[ $stage == pwn ]]; then sleep 12; fi
  ssh_guest 'export OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; omarchy-shell notifications dismissAll' >/dev/null
  sleep 3
  capture_console "$stage-wallpaper"
  press meta_l-spc
  sleep 3
  capture_console "$stage-menu"
  tesseract "$RUN_DIR/$stage-menu.png" stdout --psm 11 2>/dev/null > "$RUN_DIR/$stage-menu-ocr.txt"
  if ! grep -qiE 'apps|setup|install' "$RUN_DIR/$stage-menu-ocr.txt"; then cat "$RUN_DIR/$stage-menu-ocr.txt"; echo "MENU_NOT_CONFIRMED $stage"; exit 1; fi
  press esc
  sleep 2
  if [[ $stage == pwn ]]; then
    ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; current="$HOME/.local/state/omarchy/current/theme"; omarchy-shell shell ping; omarchy-shell shell applyTheme "$(base64 -w 0 "$current/colors.toml")" "$(base64 -w 0 "$current/shell.toml")"' 
    sleep 3
    press meta_l-spc
    sleep 3
    capture_console 'pwn-menu-forced-apply'
    press esc
    sleep 2
  fi
  ssh_guest 'export LANG=C.UTF-8 OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); omarchy-launch-about >/tmp/about-launch.log 2>&1 &' >/dev/null
  sleep 5
  capture_console "$stage-about"
  ssh_guest 'export XDG_RUNTIME_DIR=/run/user/$(id -u); export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); hyprctl clients -j | jq -e "any(.[]; .mapped and .class == \"org.omarchy.about\")"' >/dev/null
  press spc
  sleep 2
  echo "COMPARISON_SCREENS_CAPTURED $stage"
done
