#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the Pwn4rchy development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-lock-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn.tar.gz"
ssh_guest 'set -eu; mkdir -p /tmp/pwn-check; tar -xzf /tmp/pwn.tar.gz -C /tmp/pwn-check; cd /tmp/pwn-check/pwn4rchy; ./install.sh --desktop-only >/tmp/pwn-install.log; export LANG=C.UTF-8 OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); "$HOME/.local/bin/pwn" theme set pwn4rchy; cmp desktop/theme/backgrounds/pwn4rchy.png "$HOME/.local/state/omarchy/current/background"; omarchy-shell notifications dismissAll; omarchy-shell lock lock'
sleep 5
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; omarchy-shell lock status | tee /tmp/lock-status; jq -e ".secure == true and .sessionLocked == true" /tmp/lock-status >/dev/null; echo LOCK_SECURE_OK'
press shift
sleep 3
capture_console "pwn-native-lock"
type_text "$GUEST_PASSWORD"
press ret
sleep 5
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; test "$(omarchy-shell lock isLocked)" = false; echo LOCK_PASSWORD_UNLOCK_OK'
