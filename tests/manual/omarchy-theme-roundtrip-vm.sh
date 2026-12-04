#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set to the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set to the Pwn4rchy development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-theme-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn4rchy-development.tar.gz"
ssh_guest 'set -eu; mkdir -p /tmp/pwn-check; tar -xzf /tmp/pwn4rchy-development.tar.gz -C /tmp/pwn-check; cd /tmp/pwn-check/pwn4rchy; ./install.sh --desktop-only >/tmp/pwn-install.log'
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); omarchy theme current; omarchy theme set pwn4rchy; test "$(omarchy theme current)" = Pwn4rchy; omarchy theme current; omarchy menu refresh; omarchy menu summon pwn4rchy'
sleep 5
capture_console 'pwn-theme-menu'
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); omarchy theme set tokyo-night; test "$(omarchy theme current)" = "Tokyo Night"; omarchy theme current'
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); cd /tmp/pwn-check/pwn4rchy; cmp desktop/theme/colors.toml "$HOME/.config/omarchy/themes/pwn4rchy/colors.toml"; cmp desktop/theme/shell.toml "$HOME/.config/omarchy/themes/pwn4rchy/shell.toml"; omarchy theme set pwn4rchy; test "$(omarchy theme current)" = Pwn4rchy; cmp desktop/theme/colors.toml "$HOME/.config/omarchy/themes/pwn4rchy/colors.toml"; cmp desktop/theme/shell.toml "$HOME/.config/omarchy/themes/pwn4rchy/shell.toml"; test -f "$HOME/.local/state/omarchy/current/theme/foot.ini"; omarchy menu refresh; omarchy menu summon pwn4rchy; echo ROUND_TRIP_THEME_FILES_OK'
sleep 4
capture_console 'pwn-after-theme-round-trip'
tesseract "$RUN_DIR/pwn-after-theme-round-trip.png" stdout --psm 11 2>/dev/null > "$RUN_DIR/round-trip-ocr.txt"
if ! grep -qi 'System diagnostics' "$RUN_DIR/round-trip-ocr.txt"; then cat "$RUN_DIR/round-trip-ocr.txt"; echo ROUND_TRIP_MENU_NOT_OBSERVED; exit 1; fi
echo ROUND_TRIP_MENU_OK
log 'Theme round trip finished' 
