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
wait_for_ssh 300 failure-nmap-companions-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-nmap-companions.tar.gz"
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy; mkdir /tmp/pwn-nmap-companions; tar -xzf /tmp/pwn-nmap-companions.tar.gz -C /tmp/pwn-nmap-companions; cd /tmp/pwn-nmap-companions/pwn4rchy; ./install.sh --desktop-only --no-keybinding --no-bar >/tmp/nmap-companions-install.log; "$HOME/.local/bin/pwn" launch ncat -- --version; "$HOME/.local/bin/pwn" launch nping -- --version; export LANG=C.UTF-8 XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); omarchy menu refresh; omarchy menu summon pwn4rchy.network'
sleep 3
type_text 'Ncat'
sleep 2
capture_console 'ncat-search'
press ret
sleep 4
ssh_guest 'pgrep -u "$(id -u)" -af "[p]wn.py terminal launch ncat"; if pgrep -u "$(id -u)" -x ncat; then echo UNEXPECTED_NCAT_PROCESS; exit 1; fi; echo NCAT_PROMPT_OPEN_WITHOUT_NCAT'
type_text '--version'
press ret
sleep 3
capture_console 'ncat-version'
tesseract "$RUN_DIR/ncat-version.png" "$RUN_DIR/ncat-version-ocr" --psm 11 2>/dev/null
if ! grep -qi 'Ncat.*version' "$RUN_DIR/ncat-version-ocr.txt"; then cat "$RUN_DIR/ncat-version-ocr.txt"; echo NCAT_VERSION_NOT_OBSERVED; exit 1; fi
type_text ':q'
press ret
sleep 1
press ret
sleep 2
ssh_guest 'if pgrep -u "$(id -u)" -af "[p]wn.py terminal launch ncat"; then exit 1; fi; echo NMAP_COMPANIONS_OK'
