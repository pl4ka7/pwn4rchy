#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the Pwn4rchy development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-personal-border-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn.tar.gz"
ssh_guest 'set -eu; mkdir -p /tmp/pwn-check "$HOME/.config/omarchy/themes/pwn4rchy"; tar -xzf /tmp/pwn.tar.gz -C /tmp/pwn-check; cd /tmp/pwn-check/pwn4rchy; sed "s/accent = \"#ff3b5c\"/accent = \"#4a98d9\"/" desktop/theme/colors.toml > "$HOME/.config/omarchy/themes/pwn4rchy/colors.toml"; cp "$HOME/.config/omarchy/themes/pwn4rchy/colors.toml" /tmp/personal-colors; ./install.sh --desktop-only >/tmp/install.log; cmp /tmp/personal-colors "$HOME/.config/omarchy/themes/pwn4rchy/colors.toml"; export LANG=C.UTF-8 OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); "$HOME/.local/bin/pwn" theme set pwn4rchy; test "$(omarchy theme current)" = Pwn4rchy; cmp /tmp/personal-colors "$HOME/.local/state/omarchy/current/theme/colors.toml"; hyprctl -j getoption general:col.active_border | tee /tmp/border.json; jq -e ".gradient | ascii_downcase | startswith(\"ff4a98d9\")" /tmp/border.json >/dev/null; echo PERSONAL_BORDER_PRESERVED_OK; omarchy-launch-screensaver force >/tmp/screensaver.log 2>&1 &'
sleep 7
ssh_guest 'set -eu; pid=$(pgrep -x ttfx | head -1); tr "\000" " " < "/proc/$pid/cmdline" | tee /tmp/ttfx-command; grep -q -- "--final-gradient-stops FF3B5C E8E3DA" /tmp/ttfx-command; echo SCREENSAVER_PALETTE_ACTIVE_OK'
press spc
