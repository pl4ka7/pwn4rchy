#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the candidate development archive}"
: "${PWN_FULL_PARENT_DISK:?Set a stopped VM disk with the full catalog installed}"
: "${PWN_FULL_PARENT_OVMF:?Set its matching stopped VM firmware variables}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
qemu-img create -f qcow2 -F qcow2 -b "$PWN_FULL_PARENT_DISK" "$RUN_DIR/run.qcow2" >/dev/null
cp "$PWN_FULL_PARENT_OVMF" "$RUN_DIR/OVMF_VARS.4m.fd"
ACTIVE_OVMF="$RUN_DIR/OVMF_VARS.4m.fd"
start_vm "$RUN_DIR/run.qcow2" "$RUN_DIR/serial.log"
wait_for_ssh 300 failure-wavemon-diagnostic-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-wavemon.tar.gz"
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy; mkdir /tmp/pwn-wavemon; tar -xzf /tmp/pwn-wavemon.tar.gz -C /tmp/pwn-wavemon; cd /tmp/pwn-wavemon/pwn4rchy; ./install.sh --desktop-only >/tmp/wavemon-desktop.log; pacman -Q wavemon; iw dev; set +e; TERM=xterm-256color timeout 8s script -qefc "$HOME/.local/bin/pwn launch wavemon" /dev/null </dev/null; echo WAVEMON_CLI_EXIT=$?; set -e; export LANG=C.UTF-8 XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); "$HOME/.local/bin/pwn" theme set pwn4rchy; omarchy menu refresh; omarchy menu summon pwn4rchy.wireless'
sleep 3
type_text 'Wireless monitor'
sleep 2
capture_console 'wavemon-search'
press ret
sleep 6
capture_console 'wavemon-after-launch'
ssh_guest 'pgrep -u "$(id -u)" -af "[p]wn.py terminal launch wavemon"; echo WAVEMON_MESSAGE_TERMINAL_HELD'
press ret
sleep 2
ssh_guest 'if pgrep -u "$(id -u)" -af "[p]wn.py terminal launch wavemon"; then exit 1; fi; echo WAVEMON_MESSAGE_TERMINAL_CLOSED'
