#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO checkout}"
: "${PWN_PACKAGE:?Set the candidate development archive}"
: "${PWN_PROFILE_PARENT_DISK:?Set a stopped Omarchy VM disk with AFL++}"
: "${PWN_PROFILE_PARENT_OVMF:?Set its matching stopped VM firmware variables}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
qemu-img create -f qcow2 -F qcow2 -b "$PWN_PROFILE_PARENT_DISK" "$RUN_DIR/run.qcow2" >/dev/null
cp "$PWN_PROFILE_PARENT_OVMF" "$RUN_DIR/OVMF_VARS.4m.fd"
ACTIVE_OVMF="$RUN_DIR/OVMF_VARS.4m.fd"
start_vm "$RUN_DIR/run.qcow2" "$RUN_DIR/serial.log"
wait_for_ssh 300 failure-afl-check-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-afl-check.tar.gz"
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy; mkdir /tmp/pwn-afl-check-source; tar -xzf /tmp/pwn-afl-check.tar.gz -C /tmp/pwn-afl-check-source; cd /tmp/pwn-afl-check-source/pwn4rchy; ./install.sh --desktop-only --no-keybinding --no-bar >/tmp/pwn-afl-check-desktop.log; sudo nft add table inet pwn_afl_only; sudo nft add chain inet pwn_afl_only output "{ type filter hook output priority -5; policy accept; }"; sudo nft add rule inet pwn_afl_only output ct state new ip daddr != 127.0.0.0/8 drop; sudo nft add rule inet pwn_afl_only output ct state new ip6 daddr != ::1 drop; python3 tests/manual/afl-check-fixture-vm.py'
