#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO checkout}"
: "${PWN_PACKAGE:?Set the candidate development archive}"
: "${PWN_PROFILE_PARENT_DISK:?Set a stopped VM disk with the BaaRai fixture}"
: "${PWN_PROFILE_PARENT_OVMF:?Set its matching stopped VM firmware variables}"
SCRIPT_DIR=$(cd -- "$(dirname -- "$0")" && pwd)
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
qemu-img create -f qcow2 -F qcow2 -b "$PWN_PROFILE_PARENT_DISK" "$RUN_DIR/run.qcow2" >/dev/null
cp "$PWN_PROFILE_PARENT_OVMF" "$RUN_DIR/OVMF_VARS.4m.fd"
ACTIVE_OVMF="$RUN_DIR/OVMF_VARS.4m.fd"
start_vm "$RUN_DIR/run.qcow2" "$RUN_DIR/serial.log"
wait_for_ssh 300 failure-baarai-restored-start-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-restored-start.tar.gz"
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$SCRIPT_DIR/baarai-restored-start-guest-vm.sh" "$GUEST_USER@127.0.0.1:/tmp/pwn-restored-start-guest.sh"
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy; mkdir /tmp/pwn-restored-start; tar -xzf /tmp/pwn-restored-start.tar.gz -C /tmp/pwn-restored-start; cd /tmp/pwn-restored-start/pwn4rchy; ./install.sh --desktop-only --no-keybinding --no-bar >/tmp/pwn-restored-start-install.log; sudo nft add table inet pwn_restore_only; sudo nft add chain inet pwn_restore_only output "{ type filter hook output priority -5; policy accept; }"; sudo nft add rule inet pwn_restore_only output ct state new ip daddr != 127.0.0.0/8 drop; sudo nft add rule inet pwn_restore_only output ct state new ip6 daddr != ::1 drop; bash /tmp/pwn-restored-start-guest.sh'
