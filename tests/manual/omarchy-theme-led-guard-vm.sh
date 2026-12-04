#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-theme-led-guard
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn.tar.gz"
ssh_guest 'set -eu; mkdir -p /tmp/pwn-check "$HOME/.config/omarchy/themes/pwn4rchy"; tar -xzf /tmp/pwn.tar.gz -C /tmp/pwn-check; printf "#123456\n" > "$HOME/.config/omarchy/themes/pwn4rchy/keyboard.rgb"; cp "$HOME/.config/omarchy/themes/pwn4rchy/keyboard.rgb" /tmp/personal-rgb; cd /tmp/pwn-check/pwn4rchy; ./install.sh --desktop-only >/tmp/install.log; export LANG=C.UTF-8 OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); before=$(omarchy theme current); if "$HOME/.local/bin/pwn" theme set pwn4rchy >/tmp/blocked.log 2>&1; then echo UNEXPECTED_THEME_APPLY; exit 1; fi; grep -F "contains a personal value" /tmp/blocked.log; test "$(omarchy theme current)" = "$before"; cmp "$HOME/.config/omarchy/themes/pwn4rchy/keyboard.rgb" /tmp/personal-rgb; echo PERSONAL_KEYBOARD_THEME_BLOCKED_OK; printf "\n" > "$HOME/.config/omarchy/themes/pwn4rchy/keyboard.rgb"; "$HOME/.local/bin/pwn" theme set pwn4rchy; test "$(omarchy theme current)" = Pwn4rchy; test -z "$(tr -d "[:space:]" < "$HOME/.local/state/omarchy/current/theme/keyboard.rgb")"; echo EMPTY_KEYBOARD_THEME_APPLIED_OK'
