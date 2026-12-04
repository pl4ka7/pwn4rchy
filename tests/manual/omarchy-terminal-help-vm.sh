#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the candidate development archive}"
: "${PWN_PROFILE_PARENT_DISK:?Set a stopped VM disk with Nmap}"
: "${PWN_PROFILE_PARENT_OVMF:?Set its matching stopped VM firmware variables}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
qemu-img create -f qcow2 -F qcow2 -b "$PWN_PROFILE_PARENT_DISK" "$RUN_DIR/run.qcow2" >/dev/null
cp "$PWN_PROFILE_PARENT_OVMF" "$RUN_DIR/OVMF_VARS.4m.fd"
ACTIVE_OVMF="$RUN_DIR/OVMF_VARS.4m.fd"
start_vm "$RUN_DIR/run.qcow2" "$RUN_DIR/serial.log"
wait_for_ssh 300 failure-terminal-help-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-terminal-help.tar.gz"
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy; mkdir /tmp/pwn-terminal-help; tar -xzf /tmp/pwn-terminal-help.tar.gz -C /tmp/pwn-terminal-help; cd /tmp/pwn-terminal-help/pwn4rchy; ./install.sh --desktop-only --no-keybinding --no-bar >/tmp/terminal-help-install.log; command -v man; pacman -Q nmap; export LANG=C.UTF-8 XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); omarchy menu refresh; omarchy menu summon pwn4rchy.network'
sleep 3
type_text 'Nmap'
sleep 2
press ret
sleep 5
capture_console 'nmap-help-open'
ssh_guest 'pgrep -u "$(id -u)" -af "[p]wn.py terminal launch nmap"; if pgrep -u "$(id -u)" -x nmap; then echo UNEXPECTED_NMAP_PROCESS; exit 1; fi; echo LAUNCHER_OPEN_WITHOUT_NMAP'
type_text ':help'
press ret
sleep 4
capture_console 'nmap-help-repeat'
tesseract "$RUN_DIR/nmap-help-repeat.png" "$RUN_DIR/nmap-help-repeat-ocr" --psm 11 2>/dev/null
cat "$RUN_DIR/nmap-help-repeat-ocr.txt"
if ! grep -qiE 'manual truncated|manuale.*tronc|no local manual|manual viewer unavailable|could not read the local manual' "$RUN_DIR/nmap-help-repeat-ocr.txt"; then echo HELP_RESULT_NOT_OBSERVED; exit 1; fi
type_text ':q'
press ret
sleep 2
press ret
sleep 2
ssh_guest 'if pgrep -u "$(id -u)" -af "[p]wn.py terminal launch nmap"; then exit 1; fi; echo TERMINAL_HELP_MENU_OK'
