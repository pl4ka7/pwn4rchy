#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the Pwn4rchy development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-sddm-preview-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn.tar.gz"
ssh_guest 'set -eu; mkdir -p /tmp/pwn-check; tar -xzf /tmp/pwn.tar.gz -C /tmp/pwn-check; export LANG=C.UTF-8 OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); omarchy-shell notifications dismissAll; sddm-greeter-qt6 --test-mode --theme /tmp/pwn-check/pwn4rchy/desktop/sddm/pwn4rchy >/tmp/sddm-preview.log 2>&1 &'
sleep 7
ssh_guest 'set -eu; pgrep -x sddm-greeter-qt >/dev/null || pgrep -f "[s]ddm-greeter-qt6 --test-mode" >/dev/null; echo SDDM_TEST_PREVIEW_RUNNING'
capture_console "sddm-pwn-test-preview"
