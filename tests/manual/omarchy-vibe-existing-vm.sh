#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_VIBE_PARENT_DISK:?Set a stopped VM disk with an upstream Vibe install}"
: "${PWN_VIBE_PARENT_OVMF:?Set its matching stopped VM firmware variables}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
qemu-img create -f qcow2 -F qcow2 -b "$PWN_VIBE_PARENT_DISK" "$RUN_DIR/run.qcow2" >/dev/null
cp "$PWN_VIBE_PARENT_OVMF" "$RUN_DIR/OVMF_VARS.4m.fd"
ACTIVE_OVMF="$RUN_DIR/OVMF_VARS.4m.fd"
start_vm "$RUN_DIR/run.qcow2" "$RUN_DIR/serial.log"
wait_for_ssh 300 failure-vibe-existing-boot
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy; receipt="$HOME/.local/share/uv/tools/mistral-vibe/uv-receipt.toml"; cp "$receipt" /tmp/vibe-receipt-before; sha256sum "$(readlink -f "$(command -v vibe)")" > /tmp/vibe-binary-before; test ! -f "$HOME/.config/omarchy/defaults/agent" || cp "$HOME/.config/omarchy/defaults/agent" /tmp/vibe-agent-before; script -qefc "$HOME/.local/bin/pwn install vibe" /dev/null </dev/null; cmp "$receipt" /tmp/vibe-receipt-before; sha256sum -c /tmp/vibe-binary-before; if test -f /tmp/vibe-agent-before; then cmp /tmp/vibe-agent-before "$HOME/.config/omarchy/defaults/agent"; else test ! -e "$HOME/.config/omarchy/defaults/agent"; fi; echo UPSTREAM_INSTALL_PRESERVED_OK'
ssh_guest 'set -eu; export LANG=C.UTF-8 OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); "$HOME/.local/bin/pwn" theme set pwn4rchy; omarchy menu refresh; omarchy menu summon pwn4rchy.ai'
sleep 3
capture_console "vibe-menu-pwn"
type_text "Mistral Vibe"
sleep 2
press ret
sleep 8
capture_console "vibe-onboarding-pwn"
ssh_guest 'pgrep -u "$(id -u)" -af "[v]ibe"; echo VIBE_PWN_MENU_PROCESS_OBSERVED'
