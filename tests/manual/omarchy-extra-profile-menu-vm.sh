#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the candidate development archive}"
: "${PWN_PROFILE_PARENT_DISK:?Set a stopped VM disk with an installed profile}"
: "${PWN_PROFILE_PARENT_OVMF:?Set its matching stopped VM firmware variables}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
qemu-img create -f qcow2 -F qcow2 -b "$PWN_PROFILE_PARENT_DISK" "$RUN_DIR/run.qcow2" >/dev/null
cp "$PWN_PROFILE_PARENT_OVMF" "$RUN_DIR/OVMF_VARS.4m.fd"
ACTIVE_OVMF="$RUN_DIR/OVMF_VARS.4m.fd"
start_vm "$RUN_DIR/run.qcow2" "$RUN_DIR/serial.log"
wait_for_ssh 300 failure-profile-display-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-profile-display.tar.gz"
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy; mkdir /tmp/pwn-profile-display; tar -xzf /tmp/pwn-profile-display.tar.gz -C /tmp/pwn-profile-display; cd /tmp/pwn-profile-display/pwn4rchy; ./install.sh --desktop-only >/tmp/profile-display-install.log || { cat /tmp/profile-display-install.log; exit 1; }; "$HOME/.local/bin/pwn" profiles | python3 -c "import sys; lines=sys.stdin.read().splitlines(); assert lines and max(map(len,lines)) <= 78, max(map(len,lines), default=0); print(\"PROFILE_LINES_AT_MOST_78_OK\")"; export LANG=C.UTF-8 XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); omarchy menu refresh; omarchy menu summon pwn4rchy.profiles'
sleep 3
type_text 'Install Fuzzing'
sleep 2
capture_console 'profile-fuzzing-search'
tesseract "$RUN_DIR/profile-fuzzing-search.png" stdout --psm 11 2>/dev/null > "$RUN_DIR/profile-fuzzing-search-ocr.txt"
cat "$RUN_DIR/profile-fuzzing-search-ocr.txt"
