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
wait_for_ssh 300 failure-monitor-launchers-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-monitor.tar.gz"
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy; mkdir /tmp/pwn-monitor; tar -xzf /tmp/pwn-monitor.tar.gz -C /tmp/pwn-monitor; cd /tmp/pwn-monitor/pwn4rchy; ./install.sh --desktop-only >/tmp/monitor-desktop.log; sudo nft add table inet pwn_vm_only; sudo nft add chain inet pwn_vm_only output "{ type filter hook output priority -5; policy accept; }"; sudo nft add rule inet pwn_vm_only output ct state new ip daddr != 127.0.0.0/8 drop; sudo nft add rule inet pwn_vm_only output ct state new ip6 daddr != ::1 drop; export LANG=C.UTF-8 XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); "$HOME/.local/bin/pwn" theme set pwn4rchy; omarchy menu refresh; omarchy menu summon pwn4rchy.training'
sleep 3
type_text 'System monitor'
sleep 2
press ret
sleep 5
capture_console 'btop-opened'
ssh_guest 'pgrep -u "$(id -u)" -x btop >/dev/null; echo BTOP_PROCESS_OBSERVED'
type_text q
sleep 3
press ret
sleep 2
ssh_guest 'if pgrep -u "$(id -u)" -x btop >/dev/null; then exit 1; fi; echo BTOP_CLOSED'
ssh_guest 'export OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; omarchy menu summon pwn4rchy.wireless'
sleep 3
type_text 'Wireless monitor'
sleep 2
press ret
sleep 5
capture_console 'wavemon-without-wireless'
ssh_guest 'export XDG_RUNTIME_DIR=/run/user/$(id -u); pgrep -u "$(id -u)" -af "[w]avemon|[p]wn.py terminal launch wavemon" || true; iw dev; echo WAVEMON_SCREEN_CAPTURED'
