#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO checkout}"
: "${PWN_OLD_PACKAGE:?Set the previous development archive}"
: "${PWN_PACKAGE:?Set the new development archive}"
: "${PWN_PROFILE_PARENT_DISK:?Set a stopped VM disk after the cross-version test}"
: "${PWN_PROFILE_PARENT_OVMF:?Set its matching stopped VM firmware variables}"
SCRIPT_DIR=$(cd -- "$(dirname -- "$0")" && pwd)
old_hash=$(tar -xOf "$PWN_OLD_PACKAGE" pwn4rchy/omarchy/pwn.py | sha256sum | cut -d' ' -f1)
new_hash=$(tar -xOf "$PWN_PACKAGE" pwn4rchy/omarchy/pwn.py | sha256sum | cut -d' ' -f1)
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
qemu-img create -f qcow2 -F qcow2 -b "$PWN_PROFILE_PARENT_DISK" "$RUN_DIR/run.qcow2" >/dev/null
cp "$PWN_PROFILE_PARENT_OVMF" "$RUN_DIR/OVMF_VARS.4m.fd"
ACTIVE_OVMF="$RUN_DIR/OVMF_VARS.4m.fd"
start_vm "$RUN_DIR/run.qcow2" "$RUN_DIR/serial.log"
wait_for_ssh 300 failure-cross-rollback-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$SCRIPT_DIR/cross-version-rollback-fixture-vm.py" "$GUEST_USER@127.0.0.1:/tmp/pwn-cross-rollback-fixture.py"
ssh_guest "set -eu; sudo nft add table inet pwn_rollback_only; sudo nft add chain inet pwn_rollback_only output '{ type filter hook output priority -5; policy accept; }'; sudo nft add rule inet pwn_rollback_only output ct state new ip daddr != 127.0.0.0/8 drop; sudo nft add rule inet pwn_rollback_only output ct state new ip6 daddr != ::1 drop; python3 /tmp/pwn-cross-rollback-fixture.py $old_hash $new_hash"
