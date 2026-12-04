#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the candidate development archive}"
: "${PWN_PROFILE_PARENT_DISK:?Set a stopped VM disk with the Cloud profile installed}"
: "${PWN_PROFILE_PARENT_OVMF:?Set its matching stopped VM firmware variables}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
qemu-img create -f qcow2 -F qcow2 -b "$PWN_PROFILE_PARENT_DISK" "$RUN_DIR/run.qcow2" >/dev/null
cp "$PWN_PROFILE_PARENT_OVMF" "$RUN_DIR/OVMF_VARS.4m.fd"
ACTIVE_OVMF="$RUN_DIR/OVMF_VARS.4m.fd"
start_vm "$RUN_DIR/run.qcow2" "$RUN_DIR/serial.log"
wait_for_ssh 300 failure-podman-fix-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-podman.tar.gz"
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy; mkdir /tmp/pwn-podman; tar -xzf /tmp/pwn-podman.tar.gz -C /tmp/pwn-podman; cd /tmp/pwn-podman/pwn4rchy; ./install.sh --desktop-only >/tmp/podman-desktop.log; sudo nft add table inet pwn_vm_only; sudo nft add chain inet pwn_vm_only output "{ type filter hook output priority -5; policy accept; }"; sudo nft add rule inet pwn_vm_only output ct state new ip daddr != 127.0.0.0/8 drop; sudo nft add rule inet pwn_vm_only output ct state new ip6 daddr != ::1 drop; export LANG=C.UTF-8 XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); pacman -Q podman; "$HOME/.local/bin/pwn" launch podman >/tmp/podman-output.log 2>&1 || { cat /tmp/podman-output.log; exit 1; }; cat /tmp/podman-output.log; grep -q REPOSITORY /tmp/podman-output.log; echo PODMAN_LIST_OK; "$HOME/.local/bin/pwn" theme set pwn4rchy; omarchy menu refresh; omarchy menu summon pwn4rchy.cloud'
sleep 3
type_text 'Local Podman images'
sleep 2
press ret
sleep 5
capture_console 'podman-list'
ssh_guest 'pgrep -u "$(id -u)" -af "[p]wn.py terminal launch podman"; echo PODMAN_MENU_TERMINAL_OK'
