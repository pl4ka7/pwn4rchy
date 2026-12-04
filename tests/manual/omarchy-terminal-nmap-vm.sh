#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PROFILE_PARENT_DISK:?Set a stopped VM disk with the Network profile}"
: "${PWN_PROFILE_PARENT_OVMF:?Set its matching stopped VM firmware variables}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
qemu-img create -f qcow2 -F qcow2 -b "$PWN_PROFILE_PARENT_DISK" "$RUN_DIR/run.qcow2" >/dev/null
cp "$PWN_PROFILE_PARENT_OVMF" "$RUN_DIR/OVMF_VARS.4m.fd"
ACTIVE_OVMF="$RUN_DIR/OVMF_VARS.4m.fd"
start_vm "$RUN_DIR/run.qcow2" "$RUN_DIR/serial.log"
wait_for_ssh 300 failure-terminal-nmap-boot
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy LANG=C.UTF-8 XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); sudo nft add table inet pwn_vm_only; sudo nft add chain inet pwn_vm_only output "{ type filter hook output priority -5; policy accept; }"; sudo nft add rule inet pwn_vm_only output ct state new ip daddr != 127.0.0.0/8 drop; sudo nft add rule inet pwn_vm_only output ct state new ip6 daddr != ::1 drop; "$HOME/.local/bin/pwn" theme set pwn4rchy; omarchy menu refresh; omarchy menu summon pwn4rchy.network'
sleep 3
type_text 'Nmap'
sleep 2
capture_console 'nmap-search'
press ret
sleep 4
capture_console 'nmap-prompt'
type_text '--version'
press ret
sleep 4
capture_console 'nmap-version'
type_text 'sudo nmap --version'
press ret
sleep 4
capture_console 'nmap-sudo-version'
tesseract "$RUN_DIR/nmap-sudo-version.png" "$RUN_DIR/nmap-sudo-version-ocr" --psm 11 2>/dev/null
if ! grep -qiE 'n[mn]ap version' "$RUN_DIR/nmap-sudo-version-ocr.txt"; then cat "$RUN_DIR/nmap-sudo-version-ocr.txt"; echo NMAP_VERSION_NOT_OBSERVED; exit 1; fi
if ! grep -qiE 'sudo.*nmap.*version' "$RUN_DIR/nmap-sudo-version-ocr.txt"; then cat "$RUN_DIR/nmap-sudo-version-ocr.txt"; echo SUDO_COMMAND_NOT_OBSERVED; exit 1; fi
ssh_guest 'pgrep -u "$(id -u)" -af "[p]wn.py terminal launch nmap"; echo NMAP_INTERACTIVE_STILL_OPEN'
type_text ':q'
press ret
sleep 2
capture_console 'nmap-exit'
press ret
sleep 2
ssh_guest 'if pgrep -u "$(id -u)" -af "[p]wn.py terminal launch nmap"; then exit 1; fi; echo NMAP_INTERACTIVE_CLOSED'
