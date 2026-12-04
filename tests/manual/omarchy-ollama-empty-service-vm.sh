#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the candidate development archive}"
: "${PWN_FULL_PARENT_DISK:?Set a stopped Omarchy VM disk with Ollama}"
: "${PWN_FULL_PARENT_OVMF:?Set its matching stopped VM firmware variables}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
qemu-img create -f qcow2 -F qcow2 -b "$PWN_FULL_PARENT_DISK" "$RUN_DIR/run.qcow2" >/dev/null
cp "$PWN_FULL_PARENT_OVMF" "$RUN_DIR/OVMF_VARS.4m.fd"
ACTIVE_OVMF="$RUN_DIR/OVMF_VARS.4m.fd"
start_vm "$RUN_DIR/run.qcow2" "$RUN_DIR/serial.log"
wait_for_ssh 300 failure-ollama-empty-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-ollama-empty.tar.gz"
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" tests/manual/ollama-empty-service-fixture-vm.py "$GUEST_USER@127.0.0.1:/tmp/ollama-empty-service-fixture-vm.py"
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy; mkdir /tmp/pwn-ollama-empty; tar -xzf /tmp/pwn-ollama-empty.tar.gz -C /tmp/pwn-ollama-empty; cd /tmp/pwn-ollama-empty/pwn4rchy; ./install.sh --desktop-only >/tmp/ollama-empty-desktop.log; sudo nft add table inet pwn_vm_only; sudo nft add chain inet pwn_vm_only output "{ type filter hook output priority -5; policy accept; }"; sudo nft add rule inet pwn_vm_only output ct state new ip daddr != 127.0.0.0/8 drop; sudo nft add rule inet pwn_vm_only output ct state new ip6 daddr != ::1 drop; export XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; pacman -Q ollama; python3 /tmp/ollama-empty-service-fixture-vm.py'
