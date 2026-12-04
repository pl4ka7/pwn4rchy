#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO checkout}"
: "${PWN_PROFILE_PARENT_DISK:?Set a stopped VM disk with the remote fixture installed}"
: "${PWN_PROFILE_PARENT_OVMF:?Set its matching stopped VM firmware variables}"
SCRIPT_DIR=$(cd -- "$(dirname -- "$0")" && pwd)
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
qemu-img create -f qcow2 -F qcow2 -b "$PWN_PROFILE_PARENT_DISK" "$RUN_DIR/run.qcow2" >/dev/null
cp "$PWN_PROFILE_PARENT_OVMF" "$RUN_DIR/OVMF_VARS.4m.fd"
ACTIVE_OVMF="$RUN_DIR/OVMF_VARS.4m.fd"
start_vm "$RUN_DIR/run.qcow2" "$RUN_DIR/serial.log"
wait_for_ssh 300 failure-remote-framebuffer-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$SCRIPT_DIR/remote-loopback-fixture-vm.py" "$GUEST_USER@127.0.0.1:/tmp/pwn-remote-framebuffer.py"
ssh_guest 'set -eu; sudo nft add table inet pwn_remote_frame_only; sudo nft add chain inet pwn_remote_frame_only output "{ type filter hook output priority -5; policy accept; }"; sudo nft add rule inet pwn_remote_frame_only output ct state new ip daddr != 127.0.0.0/8 drop; sudo nft add rule inet pwn_remote_frame_only output ct state new ip6 daddr != ::1 drop; python3 /tmp/pwn-remote-framebuffer.py'
